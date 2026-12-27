'use client';

import { useEffect, useState } from 'react';
import { BadgeCheck, CircleSlash, HandCoins, Handshake, ReceiptSwissFranc, Workflow, type LucideIcon } from 'lucide-react';
import { jumpTo } from '@/lib/jump';
import { api, ApiError } from '@/lib/api';
import { useAction, fieldOf } from '@/lib/use-action';
import { TEMPLATE_WORDS } from '@/lib/vocab';
import { WORDS } from '@/lib/words';
import { Label } from '@/components/erp/controls';
import { Card } from '@/components/erp/detail-frame';
import { Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { FinishChoice, StartChoice } from '@/components/erp/template/template-steps';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { sameSentence } from '@/lib/version-draft';
import { DraftBadge, DraftBand, StoppedRelease } from '@/components/erp/version-draft-note';
import { contentOf, versionsText, type TemplateForm } from '@/lib/template-draft';
import type { ReleaseDraft } from '@/lib/use-version-draft';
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

/** Was der Server beim Freigeben abweist: das Feld und sein Satz. */
export interface Refused { field: string | null; msg: string | null }

/** ►► **Die Abweisung, und der Weg zu ihrem Feld** ◄◄ – der Knopf steht unten, die Lücke oft weit oben oder in einer anderen
 *  Kachel: die Seite geht zum Feld, das der Server nennt. */
export function useRefused() {
  const [refused, setRefused] = useState<Refused>({ field: null, msg: null });
  useEffect(() => {
    if (!refused.field) return;
    const names = refused.field.split('.').map((_, i, all) => all.slice(0, all.length - i).join('.'));
    const el = names.map((n) => document.querySelector(['name', 'data-field'].map((a) => `[data-record-pane] [${a}="${n}"]`).join())).find(Boolean);
    jumpTo(el, 'center');
  }, [refused]);
  return { refused, setRefused };
}

const billingOf = (form: TemplateForm): Billing | null =>
  (form.billing && (BILLING_ORDER as string[]).includes(form.billing) ? form.billing as Billing : null);

/**
 * ►►► **Der Ablauf einer Vorlage – der Rahmen der nächsten Fassung** (Zielbild 5.1, E2; D1; R1 Punkt 1). ◄◄◄
 *
 * Zuoberst der **Name** (er gehört zur Fassung), dann der **Start** (ohne Stück · vorhandene · neue Stücke), die
 * **Verrechnung** als EINE Pflichtfrage mit vier Knöpfen, nichts vorbelegt (mit dem Anteil der Anzahlung in
 * Prozent), der **Schluss**. Die Schritte (E10a) sind ihre eigene Kachel darunter (`template-steps`), das Freigeben auch
 * (`TemplateRelease`). Vor der ersten Fassung speichert der Name selbst (`free`).
 */
export function TemplateFlow({ template, form, setForm, draft, free, refused }: {
  template: Template; form: TemplateForm; setForm: (f: TemplateForm) => void; draft: ReleaseDraft; free: boolean; refused: Refused;
}) {
  const may = template.may_release;
  const billing = billingOf(form);
  const count = template.versions.length;
  return (
    <Card title="Ablauf" icon={Workflow} jump anchor="ablauf" info="Name, Start, Verrechnung, Schluss und die Schritte – gilt erst mit der nächsten Fassung."
      right={draft.dirty && <DraftBadge base={draft.base} latest={count} />}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
        {!may ? <GateLock sentence={template.release_problem ?? ''} />
          : count > 0 && !draft.dirty && <Quiet>{versionsText(template.versions)} Ändern Sie etwas, dann entsteht {WORDS.version} {count + 1}.</Quiet>}
        <Field name="name" label="Name" required value={form.name} onChange={(name) => setForm({ ...form, name })} maxLength={200}
          readOnly={!free && !may} info={free ? undefined : `Der Name gehört zur ${WORDS.version} – er ändert sich nur mit ihr.`} />
        <StartChoice value={form.start} onChange={(start) => setForm({ ...form, start })} may={may} />
        <div>
          <Label missing={!billing}>Verrechnung</Label>
          <div className="erp-choice is-four" role="group" aria-label="Verrechnung">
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
        <FinishChoice good={form.good} papers={form.papers} start={form.start} may={may}
          error={refused.field?.startsWith('content.finish') ? refused.msg : null}
          onChange={(good, papers) => setForm({ ...form, good, papers })} />
      </div>
    </Card>
  );
}

/**
 * ►►► **Die nächste Fassung freigeben – eine eigene Kachel**, da, sobald es etwas freizugeben gibt ◄◄◄: nach der ersten Fassung
 * **nur bei einer Änderung** (sonst sagt der Ablauf, welche gilt). Das Band des Entwurfs (`DraftBand`, auch vor der ersten),
 * Grund, Knopf und «Verwerfen» (zurück auf die jüngste Fassung). Fehlt die Verrechnung, steht das Schloss mit
 * genau dem Satz des Servers – kein toter Knopf. Eine Abweisung steht an ihrem Feld **und** hier beim Knopf.
 */
export function TemplateRelease({ template, form, draft, onReleased, onRefused }: {
  template: Template; form: TemplateForm; draft: ReleaseDraft;
  onReleased: (t: Template) => void; onRefused: (e: Refused) => void;
}) {
  const { reason, setReason } = draft;
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const billing = billingOf(form);
  const n = template.versions.length + 1;
  const first = n === 1;
  const discard = draft.dirty && (
    <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
      onClick={() => { setField(null); onRefused({ field: null, msg: null }); draft.reset(); }}>
      Verwerfen
    </button>
  );
  const stopped = !template.may_release ? template.release_problem ?? '' : !first && !draft.dirty ? sameSentence(n - 1) : null;
  if (stopped != null) return draft.handgriff ? <StoppedRelease n={n} sentence={stopped} onReset={draft.reset} /> : null;
  const release = async () => {
    setField(null); onRefused({ field: null, msg: null });
    const content = contentOf(template, { ...form, billing }) as Template['draft'];
    const done = await run(() => api.releaseVersion(template.object_id, { content, reason, name: first ? null : form.name.trim() || null }),
      (e) => {
        const f = fieldOf(e);
        setField(f);
        onRefused({ field: f, msg: e instanceof ApiError ? e.message : null });
      });
    if (done) onReleased(done);
  };
  return (
    <Card title={`${WORDS.version} ${n} freigeben`} icon={BadgeCheck} jump="Freigeben" anchor="freigeben">
      {draft.dirty && <DraftBand base={draft.base} latest={n - 1} />}
      <ProposalLeft items={draft.left} />
      {billing ? (
        <Field name="reason" label="Grund" value={reason} onChange={setReason} rows={2} maxLength={2000}
          placeholder={first ? 'Erste Fassung' : 'Was ändert sich und warum?'}
          error={field === 'reason' ? error : null} />
      ) : <GateLock sentence={template.gaps[0] ?? template.release_problem ?? ''} />}
      {error && field !== 'reason' && <ErrorText msg={field === 'content.deposit_percent' ? `Anzahlung: ${error}` : error} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {billing && (
          <button type="button" className="erp-actbtn erp-actbtn-main" disabled={busy}
            onClick={() => void release()}>
            {WORDS.version} {n} freigeben
          </button>
        )}
        {discard}
      </div>
    </Card>
  );
}
