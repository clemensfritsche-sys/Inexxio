'use client';

import { useState } from 'react';
import { Building2, Plus, Unlink } from 'lucide-react';
import { api } from '@/lib/api';
import { legalForms } from '@/lib/legal-forms';
import { ObjectSelect } from '@/components/erp/object-select';
import { ErrorText } from '@/components/erp/hints';
import { Field } from '@/components/form/field';
import type { CompanyRef, NewCompany } from '@/types';
import { useAction } from '@/lib/use-action';
import { useT } from '@/lib/lang';

/**
 * ►►► **Die Firma einer Person – GENANNT, nicht gesucht** (CRM). ◄◄◄
 *
 * Es bestellt immer eine Person; die Firma ist höchstens der Rechnungsempfänger «im Namen
 * von». Bei uns ist eine fremde Firma nur ihre **Identität** – Name, Rechtsform, UID –,
 * die Anschriften gehören der Person (ihr Adressbuch).
 *
 * **Eine Person nennt ihre Firma**: die UID, sonst Name und Rechtsform. Der Server
 * erkennt sie (gleiche UID · ohne UID gleicher Name und gleiche Rechtsform) oder legt sie
 * an (`sites.resolve`) – jeder darf eine Firma anlegen, und eine Dublette ist trotzdem
 * unmöglich (Unique-Index). **Eine Liste aller Firmen sieht nur das Personal** (`search`):
 * die Kundenliste ist nichts, was ein Kunde durchblättert.
 *
 * EIN Bauteil für Konto und ERP: wer speichert, sagt der Aufrufer (`onLink`/`onCreate`).
 * **Neu nennen** geht hier im Konto und in der Maske «Neue Person» (`CompanyFields`, Inhaber 22.12.2026); am Datensatz
 * wählt das Personal eine bestehende.
 */
export function CompanyField({ company, readOnly, country, search, onLink, onCreate }: {
  company: CompanyRef | null | undefined;
  readOnly?: boolean;
  /** Land der Person – für die Vorschläge der Rechtsform. */
  country?: string | null;
  /** Nur das Personal wählt aus den bestehenden Firmen. */
  search?: boolean;
  onLink: (objectId: number | null) => Promise<unknown>;
  /** Nur im Konto – im ERP entsteht eine Firma über «+» im Feed. */
  onCreate?: (company: NewCompany) => Promise<unknown>;
}) {
  const t = useT();
  const { busy, error, setError, run: act } = useAction(t('Speichern nicht möglich.'));
  const [adding, setAdding] = useState(false);
  const [draft, setDraft] = useState<NewCompany>({ company_name: '', legal_form: '', uid_number: '' });

  const run = async (call: () => Promise<unknown>) => !!(await act(async () => { await call(); return true; }));

  async function create() {
    if (!onCreate) return;
    const ok = await run(() => onCreate({
      company_name: (draft.company_name ?? '').trim(),
      legal_form: (draft.legal_form ?? '').trim(),
      uid_number: draft.uid_number?.trim() || null,
    }));
    if (ok) {
      setAdding(false);
      setDraft({ company_name: '', legal_form: '', uid_number: '' });
    }
  }

  const ready = namesCompany(draft);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {search ? (
        <ObjectSelect<{ object_id: number; name: string }>
          label="Firma" value={company?.object_id ?? null} disabled={readOnly || busy}
          kind="company" scanLabel="Firma"
          emptyOption="Keine – Privatperson"
          selected={company ? { object_id: company.object_id, name: company.legal_name } : null}
          find={async (q) => (await api.searchCompanies(q))
            .map((c) => ({ object_id: c.object_id, name: c.legal_name }))}
          onChange={(id) => { void run(() => onLink(id)); }} />
      ) : (
        <Current company={company} busy={busy} readOnly={readOnly}
          onUnlink={() => { void run(() => onLink(null)); }} />
      )}

      {search && company?.uid_number && (
        <span className="text-xs text-fg-3 ix-tnum">{company.uid_number}</span>
      )}

      {!readOnly && !adding && onCreate && !company && (
        <button type="button" onClick={() => setAdding(true)} className="kt-add">
          <Plus size={16} /> {t('Firma angeben')}
        </button>
      )}

      {!readOnly && adding && onCreate && (
        <div className="kt-card">
          <span className="kt-card-ic"><Building2 aria-hidden /></span>
          <div style={{ flex: 1, minWidth: 0, display: 'grid', gap: 12 }}>
            <CompanyFields draft={draft} onChange={setDraft} country={country} />
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" className="kt-pill" disabled={!ready || busy}
                data-tip={ready ? undefined : t('UID – oder Firmenname und Rechtsform – fehlen.')}
                onClick={() => void create()}>
                {t('Firma übernehmen')}
              </button>
              <button type="button" className="kt-pill kt-pill--ghost" disabled={busy}
                onClick={() => { setAdding(false); setError(null); }}>
                {t('Abbrechen')}
              </button>
            </div>
          </div>
        </div>
      )}

      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** ►► **Die UID genügt** – kennt der Server sie, zählt der Name nicht; kennt er sie nicht, sagt er es, und dann gehören
 *  Name und Rechtsform dazu. ◄◄ */
export const namesCompany = (c: NewCompany) => !!c.uid_number?.trim() || (!!c.company_name?.trim() && !!c.legal_form?.trim());

/** **Die Felder einer genannten Firma** – UID, Name, Rechtsform; im Konto und in der Maske «Neue Person» dieselben. */
export function CompanyFields({ draft, onChange, country }: {
  draft: NewCompany; onChange: (c: NewCompany) => void; country?: string | null;
}) {
  const t = useT();
  const forms = legalForms(country ?? 'CH');
  return (
    <>
      <Field id="kt-uid" name="uid_number" label={t('UID')} value={draft.uid_number ?? ''} placeholder="CHE-123.456.788"
        onChange={(v) => onChange({ ...draft, uid_number: v })} />
      <div className="kt-grid2">
        <Field id="kt-firm" name="company_name" label={t('Firmenname')} value={draft.company_name ?? ''} placeholder={t('Muster')}
          onChange={(v) => onChange({ ...draft, company_name: v })} />
        <Field id="kt-form" name="legal_form" label={t('Rechtsform')} value={draft.legal_form ?? ''} list="company-field-forms"
          placeholder={forms[0] ?? 'AG'} onChange={(v) => onChange({ ...draft, legal_form: v })} />
        <datalist id="company-field-forms">
          {forms.map((f) => <option key={f} value={f} />)}
        </datalist>
      </div>
    </>
  );
}

/** Die zugeordnete Firma, wie die Person sie sieht: Name mit Rechtsform und UID. Ändern
 *  kann sie sie nicht – nur die Zuordnung lösen und eine andere nennen. */
function Current({ company, busy, readOnly, onUnlink }: {
  company: CompanyRef | null | undefined; busy: boolean; readOnly?: boolean;
  onUnlink: () => void;
}) {
  const t = useT();
  if (!company) {
    // Im Konto sagt der Knopf «Firma angeben» genug; nur wer nichts ändern kann, liest es.
    return readOnly ? <p className="kt-note">{t('Keine – Privatperson')}</p> : null;
  }
  return (
    <div className="kt-card">
      <span className="kt-card-ic"><Building2 aria-hidden /></span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <span className="kt-card-tag">{t('Firma')}</span>
        <div className="kt-card-text">
          {company.legal_name}
          {company.uid_number && <small className="ix-tnum">{company.uid_number}</small>}
        </div>
      </div>
      {!readOnly && (
        <button type="button" className="kt-round" disabled={busy} onClick={onUnlink}
          data-tip={t('Zuordnung lösen – danach bestellen Sie privat.')} aria-label={t('Zuordnung lösen')}>
          <Unlink size={16} />
        </button>
      )}
      </div>
  );
}
