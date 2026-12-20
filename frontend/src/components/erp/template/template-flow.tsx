'use client';

import { useState } from 'react';
import { CircleSlash, FileText, HandCoins, Handshake, ReceiptSwissFranc, type LucideIcon } from 'lucide-react';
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

/** Geld vor der Arbeit (R45, E4): nichts · Offerte und Zusage · dazu eine Anzahlung (`domain/template`). */
type Before = keyof typeof TEMPLATE_WORDS.money_before;
const BEFORE_ORDER: Before[] = ['nothing', 'offer', 'deposit'];
const BEFORE_ICONS: Record<Before, LucideIcon> = { nothing: FileText, offer: Handshake, deposit: HandCoins };
const BEFORE_TIP: Record<Before, string> = {
  nothing: 'Die Arbeit beginnt gleich mit dem Auftrag.',
  offer: 'Die Arbeit beginnt erst mit der Zusage zur Offerte.',
  deposit: 'Die Arbeit beginnt erst, wenn die Anzahlung bezahlt ist.',
};

/** Die Wahl «Geld vorher» des Entwurfs – eine ältere Fassung ohne Angabe: nichts. */
function beforeOf(content: Template['draft']): Before {
  const v = content.money_before;
  return v === 'offer' || v === 'deposit' ? v : 'nothing';
}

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
 * Start hat heute eine Wahl (Etikett, keine Auswahl); **Geld vorher** (R45, E4) als drei Knöpfe –
 * «Nichts vorher» · «Offerte und Zusage» · «Offerte, Zusage und Anzahlung» mit dem Anteil in Prozent;
 * Schritte kommen später; am Schluss die **Pflichtwahl** «Rechnung am Schluss» · «Keine Rechnung» als zwei grosse
 * Knöpfe, nichts vorbelegt. Darunter das Freigeben der nächsten Fassung – oder das Schloss mit dem
 * Satz des Servers (R84).
 */
export function TemplateFlow({ template, onReleased }: {
  template: Template; onReleased: (t: Template) => void;
}) {
  const [invoice, setInvoice] = useState<Invoice | null>(() => invoiceOf(template.draft));
  const start = part(template.draft, 'start');
  const pieces = lookup(TEMPLATE_WORDS.pieces, String(start.pieces ?? 'none'));
  const [before, setBefore] = useState<Before>(() => beforeOf(template.draft));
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
        <Label>Geld vorher</Label>
        <div className="erp-choice" role="group" aria-label="Geld vorher">
          {BEFORE_ORDER.map((k) => {
            const Icon = BEFORE_ICONS[k];
            return (
              <button key={k} type="button" className="erp-choice-tile" aria-pressed={before === k}
                disabled={!may} onClick={() => setBefore(k)} data-tip={BEFORE_TIP[k]}>
                <Icon size={20} aria-hidden /> {TEMPLATE_WORDS.money_before[k]}
              </button>
            );
          })}
        </div>
        {before === 'deposit' && (
          <div style={{ maxWidth: 200, marginTop: 12 }}>
            <Field name="deposit_percent" label="Anzahlung (%)" value={percent} onChange={setPercent} decimals={0}
              required readOnly={!may} info="Der Anteil am Total brutto, ganze Zahl 1–100 – vorbelegt in der Anzahlungsrechnung." />
          </div>
        )}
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
      <Release template={template} invoice={invoice} money={{ before, percent }} onReleased={onReleased} />
    </div>
  );
}

/**
 * **Die nächste Fassung freigeben** – Grund und Knopf «Fassung n freigeben» (an der Vorlage nur die Zahl). Darf ich nicht, oder
 * fehlt die Wahl am Schluss, steht das Schloss mit genau dem Satz des Servers (`release_problem`
 * bzw. die Lücke) – kein toter Knopf. Ein fehlender Grund ist die Antwort des Tors T1, am Feld.
 */
function Release({ template, invoice, money, onReleased }: {
  template: Template; invoice: Invoice | null; money: { before: Before; percent: string };
  onReleased: (t: Template) => void;
}) {
  const [reason, setReason] = useState('');
  // Der Name der nächsten Fassung – vorbelegt mit dem heutigen; nur so ändert er sich (R19).
  const [name, setName] = useState(template.name);
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const n = template.versions.length + 1;
  if (!template.may_release) return <GateLock sentence={template.release_problem ?? ''} />;
  if (!invoice) return <GateLock sentence={template.gaps[0] ?? template.release_problem ?? ''} />;
  const release = async () => {
    setField(null);
    // Der Anteil gehört nur zur Anzahlung – sonst weist der Dienst ihn ab (`domain/template.clean`).
    const content: Template['draft'] = { ...template.draft, money_before: money.before, end: { ...part(template.draft, 'end'), invoice } };
    if (money.before === 'deposit') content.deposit_percent = money.percent.trim() ? Number(money.percent) : null;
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
