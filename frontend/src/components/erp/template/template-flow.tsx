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

/** Die Verrechnung des Entwurfs – `null`, solange keine gewählt ist. */
function billingOf(content: Template['draft']): Billing | null {
  const v = content.billing;
  return typeof v === 'string' && (BILLING_ORDER as string[]).includes(v) ? v as Billing : null;
}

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
 * ►►► **Der Ablauf einer Vorlage – Start · Verrechnung · Schritte** (Zielbild 5.1, E2; D1). ◄◄◄
 *
 * Start hat heute eine Wahl (Etikett, keine Auswahl); die **Verrechnung** ist EINE Pflichtfrage als vier
 * Knöpfe, nichts vorbelegt – «Keine Rechnung» · «Rechnung am Schluss» · «Offerte → Schlussrechnung» ·
 * «Offerte → Anzahlung → Schlussrechnung» mit dem Anteil in Prozent (die Regel des Betriebs, vorbelegt in
 * der Offerte). Schritte kommen später. Darunter das Freigeben der nächsten Fassung – oder das Schloss mit
 * dem Satz des Servers (R84).
 */
export function TemplateFlow({ template, onReleased }: {
  template: Template; onReleased: (t: Template) => void;
}) {
  const [billing, setBilling] = useState<Billing | null>(() => billingOf(template.draft));
  const start = part(template.draft, 'start');
  const pieces = lookup(TEMPLATE_WORDS.pieces, String(start.pieces ?? 'none'));
  const [percent, setPercent] = useState(() => {
    const p = template.draft.deposit_percent;
    return typeof p === 'number' ? String(p) : '';
  });
  const may = template.may_release;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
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
                disabled={!may} onClick={() => setBilling(k)} data-tip={BILLING_TIP[k]}>
                <Icon size={20} aria-hidden /> {TEMPLATE_WORDS.billing[k]}
              </button>
            );
          })}
        </div>
        {billing === 'deposit' && (
          <div style={{ maxWidth: 200, marginTop: 12 }}>
            <Field name="deposit_percent" label="Anzahlung (%)" value={percent} onChange={setPercent} decimals={0}
              required readOnly={!may} info="Der Anteil am Total brutto, ganze Zahl 1–100 – vorbelegt in der Offerte, die Anzahlungsrechnung übernimmt sie." />
          </div>
        )}
      </div>
      <div>
        <Label>Schritte</Label>
        <Quiet>Schritte kommen mit der nächsten Etappe – heute läuft ein Auftrag von Start bis Schluss.</Quiet>
      </div>
      <Release template={template} billing={billing} percent={percent} onReleased={onReleased} />
    </div>
  );
}

/**
 * **Die nächste Fassung freigeben** – Grund und Knopf «Fassung n freigeben» (an der Vorlage nur die Zahl). Darf ich nicht, oder
 * fehlt die Verrechnung, steht das Schloss mit genau dem Satz des Servers (`release_problem`
 * bzw. die Lücke) – kein toter Knopf. Ein fehlender Grund ist die Antwort des Tors T1, am Feld.
 */
function Release({ template, billing, percent, onReleased }: {
  template: Template; billing: Billing | null; percent: string;
  onReleased: (t: Template) => void;
}) {
  const [reason, setReason] = useState('');
  // Der Name der nächsten Fassung – vorbelegt mit dem heutigen; nur so ändert er sich (R19).
  const [name, setName] = useState(template.name);
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const n = template.versions.length + 1;
  if (!template.may_release) return <GateLock sentence={template.release_problem ?? ''} />;
  if (!billing) return <GateLock sentence={template.gaps[0] ?? template.release_problem ?? ''} />;
  const release = async () => {
    setField(null);
    // Der Anteil gehört nur zur Anzahlung – sonst weist der Dienst ihn ab (`domain/template.clean`).
    const content: Template['draft'] = { ...template.draft, billing };
    if (billing === 'deposit') content.deposit_percent = percent.trim() ? Number(percent) : null;
    else delete content.deposit_percent;
    const done = await run(() => api.releaseVersion(template.object_id, { content, reason, name: n > 1 ? name.trim() || null : null }),
      (e) => setField(e instanceof ApiError ? e.field ?? null : null));
    if (done) { setReason(''); setName(done.name); onReleased(done); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {n > 1 && (
        <Field name="name" label="Name" value={name} onChange={setName} maxLength={200} required
          info={`Der Name gehört zur ${WORDS.version} – er ändert sich nur mit ihr.`}
          error={field === 'name' ? error : null} />
      )}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} rows={2} maxLength={2000}
        placeholder={n === 1 ? 'Erste Fassung' : 'Was ändert sich und warum?'}
        error={field === 'reason' ? error : null} />
      {error && field !== 'reason' && field !== 'name' && <ErrorText msg={field === 'content.deposit_percent' ? `Anzahlung: ${error}` : error} />}
      <div>
        <button type="button" className="erp-actbtn erp-actbtn-main" disabled={busy}
          onClick={() => void release()}>
          {WORDS.version} {n} freigeben
        </button>
      </div>
    </div>
  );
}
