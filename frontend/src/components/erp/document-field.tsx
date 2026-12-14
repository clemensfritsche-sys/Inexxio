'use client';

import { useState } from 'react';
import { FilePlus2, FileText, Lock } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { formatObjectId } from '@/lib/utils';
import { ObjectSelect } from '@/components/erp/object-select';
import { FieldFrame } from '@/components/form/field';
import { useErpNav } from '@/components/erp/obj-id';
import { DraftSheet, type DraftSeed } from '@/components/erp/document-draft';
import type { DocumentDetail, DocumentProposal, DocumentTarget } from '@/types';

/** Ein Dokument zum Wählen – in der Form, die `ObjectSelect` kennt. */
interface DocumentOption { object_id: number; name: string }

const findDocuments = (q: string): Promise<DocumentOption[]> =>
  api.getDocuments(q, 20).then((rows) => rows.map((d) => ({ object_id: d.object_id, name: `${d.art} · ${d.name}` })));

/**
 * ►►► **Ein Pflichtfeld, in dem ein Dokument steht** (Regel 6: änderbar, nie leer). ◄◄◄
 *
 * Lieferantenrechnung, Ausfuhrnachweis, Nachweis einer Absenz, AGB, Datenschutz: überall
 * dieselbe Form. Steht ein Dokument im Feld, zeigt es sich mit Nummer (Klick öffnet es); sonst
 * wählt man ein vorhandenes (Nummer oder Name – etwa den Anhang einer Mail, der schon
 * freigegeben ist) oder legt mit «Neu» eines an – über DENSELBEN Entwurf wie überall, das Feld
 * als Referenz mit Schloss. Gesetzt wird das Feld vom Dienst, in derselben Transaktion wie die
 * Freigabe; die Werte, die die KI abgelesen hat, reichen wir an das Modul weiter.
 */
export function DocumentField({ value, label, field, required = !!field, target, seed, disabled, onChange }: {
  value: number | null | undefined;
  /** Was im Feld steht – «Rechnung», «AGB» … */
  label: string;
  /** **Die Beschriftung in einem Formular** – dann hat das Feld die Form jedes Feldes daneben
   *  (`.kt-input`, «· fehlt», solange leer); ohne steht es als Zelle in einer Zeile. */
  field?: string;
  /** Pflicht (Vorgabe: mit Beschriftung) – ein freiwilliges Dokument zeigt kein «· fehlt». */
  required?: boolean;
  target: DocumentTarget & { label?: string; lock?: string };
  seed?: Omit<DraftSeed, 'target'>;
  disabled?: boolean;
  /** Nach dem Setzen – die Kacheln und Rechtstexte laden über `lib/feed.TOUCHES` selbst nach.
   *  `read` = was die KI für das Feld ablas: aus dem Entwurf, oder beim Wählen eines vorhandenen. */
  onChange?: (doc: DocumentDetail, read: Read | null) => void;
}) {
  const nav = useErpNav();
  const [drafting, setDrafting] = useState(false);
  const [changing, setChanging] = useState(false);
  const { busy: reading, error, run } = useAction();
  // Was die KI zum gewählten Dokument sagt («Der Betrag weicht ab …») – steht unter dem Feld.
  const [why, setWhy] = useState('');

  function pick(objectId: number) {
    setWhy('');
    void run(async () => {
      // Wartet das Modul darauf, liest der Server die Felder ab wie bei einem neuen (B44).
      const got = await api.setDocumentField(objectId, target);
      onChange?.(got, got);
      setWhy(got.why ?? '');
      setChanging(false);
    });
  }

  const chosen = value && !changing;
  const body = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, minWidth: 0 }}>
      {chosen ? (
        <span style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" onClick={() => nav?.(value)} disabled={!nav}
            data-tip={`Pflichtfeld – ändern ja, leeren nie`}
            style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 10px', borderRadius: 999,
                     border: '1px solid var(--border-2)', background: 'var(--bg-1)', cursor: nav ? 'pointer' : 'default',
                     font: '500 13px var(--font-body)', color: 'var(--fg-1)' }}>
            <FileText size={13} style={{ color: 'var(--fg-3)' }} />
            <span className="erp-objid" style={{ font: '500 13px var(--font-mono)', fontVariantNumeric: 'tabular-nums' }}>
              {formatObjectId(value)}
            </span>
            {label}
            <Lock size={12} style={{ color: 'var(--fg-4)' }} />
          </button>
          {!disabled && (
            <button type="button" onClick={() => setChanging(true)}
              style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer',
                       fontSize: 12.5, color: 'var(--accent-ink)' }}>ändern</button>
          )}
        </span>
      ) : (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', minWidth: 0 }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <ObjectSelect<DocumentOption> value={null} find={findDocuments} disabled={disabled}
              label={field} required={required}
              placeholder={field ? 'Nummer oder Name' : 'Dokument – Nummer oder Name'} onChange={(id) => { if (id) pick(id); }} />
          </div>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={disabled}
            style={{ height: field ? 52 : 36, flex: 'none' }} onClick={() => setDrafting(true)}>
            <FilePlus2 size={14} /> Neu
          </button>
          {changing && (
            <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ height: field ? 52 : 36, flex: 'none' }}
              onClick={() => setChanging(false)}>Abbrechen</button>
          )}
        </div>
      )}
      {/* Die KI liest die Werte ab – einige Sekunden; das muss man sehen (T3 Nr. 24). */}
      {reading && <span className="erp-skel" style={{ fontSize: 12.5, color: 'var(--accent-ink)', alignSelf: 'flex-start' }}>
        Dokument gewählt – die KI liest die Werte ab, einen Moment …</span>}
      {why && <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>{why}</span>}
      {error && <span style={{ fontSize: 12, color: 'var(--danger)' }}>{error}</span>}
      {drafting && (
        <DraftSheet seed={{ ...seed, target }} onCancel={() => setDrafting(false)}
          onFiled={(doc, proposal) => { setDrafting(false); setChanging(false); onChange?.(doc, proposal); }} />
      )}
    </div>
  );
  // Gewählt steht die Beschriftung darüber wie bei jedem Feld; leer trägt die Suche sie selbst.
  return field && chosen ? <FieldFrame label={field}>{() => body}</FieldFrame> : body;
}

/**
 * **Was die KI abgelesen hat, als Wert eines Formularfelds** – der Server bringt jeden Wert schon
 * in die Form des Feldes (Datum TT.MM.JJJJ, Betrag 1234.50, MWST-Nr., `reading.clean`). Leer
 * bleibt leer: vorbelegt wird nur, was da ist.
 */
export function readValue(read: Read | null, key: string): string {
  return String((read?.values as Record<string, unknown> | undefined)?.[key] ?? '').trim();
}

/** Was die KI für ein Feld ablas – aus dem Entwurf (`DocumentProposal`) oder beim Wählen. */
type Read = Pick<DocumentProposal, 'values'>;

/** **Ein Dokument als Verweis in einer Zeile** – Nummer, Klick öffnet es. */
export function DocLink({ objectId, label }: { objectId: number; label: string }) {
  const nav = useErpNav();
  return (
    <button type="button" onClick={() => nav?.(objectId)} disabled={!nav}
      data-tip={formatObjectId(objectId)}
      style={{ background: 'none', border: 'none', padding: 0, cursor: nav ? 'pointer' : 'default',
               font: 'inherit', color: 'var(--accent-ink)' }}>{label}</button>
  );
}
