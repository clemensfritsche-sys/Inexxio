'use client';

import { useState } from 'react';
import { CircleSlash, ReceiptSwissFranc, type LucideIcon } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { TEMPLATE_WORDS, lookup } from '@/lib/vocab';
import { WORDS } from '@/lib/words';
import { Label } from '@/components/erp/controls';
import { Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import type { Template } from '@/types';

/** Die Wahl am Schluss: Rechnung oder keine – Pflicht, ohne Vorbelegung (`domain/template`). */
export type Invoice = keyof typeof TEMPLATE_WORDS.invoice;

const INVOICE_ICONS: Record<Invoice, LucideIcon> = { at_end: ReceiptSwissFranc, none: CircleSlash };
/** Zuerst die Rechnung – der häufigere Fall (Zielbild 5.1: «Rechnung: keine | am Schluss»). */
const INVOICE_ORDER: Invoice[] = ['at_end', 'none'];

/** Ein Teil des Inhalts (`draft`), wie ihn der Server schickt – ein Objekt oder nichts. */
function part(content: Template['draft'], key: string): Record<string, unknown> {
  const v = content[key];
  return v && typeof v === 'object' && !Array.isArray(v) ? v as Record<string, unknown> : {};
}

/** Die Wahl «Rechnung» des Entwurfs – `null`, solange keine getroffen ist. */
export function invoiceOf(content: Template['draft']): Invoice | null {
  const v = part(content, 'end').invoice;
  return v === 'at_end' || v === 'none' ? v : null;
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
 * ►►► **Der Ablauf einer Vorlage – Start · Schritte · Schluss** (Zielbild 5.1, E2). ◄◄◄
 *
 * Start und Geld vorher haben heute je eine Wahl (Etikett, keine Auswahl); Schritte kommen mit
 * E3; am Schluss die **Pflichtwahl** «Rechnung am Schluss» · «Keine Rechnung» als zwei grosse
 * Knöpfe, nichts vorbelegt. Darunter das Freigeben der nächsten Fassung – oder das Schloss mit dem
 * Satz des Servers (R84).
 */
export function TemplateFlow({ template, onReleased }: {
  template: Template; onReleased: (t: Template) => void;
}) {
  const [invoice, setInvoice] = useState<Invoice | null>(() => invoiceOf(template.draft));
  const start = part(template.draft, 'start');
  const pieces = lookup(TEMPLATE_WORDS.pieces, String(start.pieces ?? 'none'));
  const before = lookup(TEMPLATE_WORDS.money_before, String(template.draft.money_before ?? 'nothing'));
  const may = template.may_release;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <Label>Start</Label>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {pieces && <Chip>{pieces}</Chip>}
          {before && <Chip>{before}</Chip>}
        </div>
      </div>
      <div>
        <Label>Schritte</Label>
        <Quiet>Schritte kommen mit der nächsten Etappe – heute läuft ein Auftrag von Start bis Schluss.</Quiet>
      </div>
      <div>
        <Label missing={!invoice}>Schluss · Rechnung</Label>
        <div className="erp-choice" role="group" aria-label="Rechnung am Schluss">
          {INVOICE_ORDER.map((k) => {
            const Icon = INVOICE_ICONS[k];
            return (
              <button key={k} type="button" className="erp-choice-tile" aria-pressed={invoice === k}
                disabled={!may} onClick={() => setInvoice(k)}>
                <Icon size={20} aria-hidden /> {TEMPLATE_WORDS.invoice[k]}
              </button>
            );
          })}
        </div>
      </div>
      <Release template={template} invoice={invoice} onReleased={onReleased} />
    </div>
  );
}

/**
 * **Die nächste Fassung freigeben** – Grund und Knopf «Fassung n freigeben» (an der Vorlage nur die Zahl). Darf ich nicht, oder
 * fehlt die Wahl am Schluss, steht das Schloss mit genau dem Satz des Servers (`release_problem`
 * bzw. die Lücke) – kein toter Knopf. Ein fehlender Grund ist die Antwort des Tors T1, am Feld.
 */
function Release({ template, invoice, onReleased }: {
  template: Template; invoice: Invoice | null; onReleased: (t: Template) => void;
}) {
  const [reason, setReason] = useState('');
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const n = template.versions.length + 1;
  if (!template.may_release) return <GateLock sentence={template.release_problem ?? ''} />;
  if (!invoice) return <GateLock sentence={template.gaps[0] ?? template.release_problem ?? ''} />;
  const release = async () => {
    setField(null);
    const content = { ...template.draft, end: { ...part(template.draft, 'end'), invoice } };
    const done = await run(() => api.releaseVersion(template.object_id, { content, reason }),
      (e) => setField(e instanceof ApiError ? e.field ?? null : null));
    if (done) { setReason(''); onReleased(done); }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Field name="reason" label="Grund" value={reason} onChange={setReason} rows={2} maxLength={2000}
        placeholder={n === 1 ? 'Erste Fassung' : 'Was ändert sich und warum?'}
        error={field === 'reason' ? error : null} />
      {error && field !== 'reason' && <ErrorText msg={error} />}
      <div>
        <button type="button" className="erp-actbtn erp-actbtn-main" disabled={busy}
          onClick={() => void release()}>
          {WORDS.version} {n} freigeben
        </button>
      </div>
    </div>
  );
}
