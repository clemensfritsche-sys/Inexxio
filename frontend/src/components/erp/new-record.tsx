'use client';

import { useState } from 'react';
import { api } from '@/lib/api';
import { legalForms } from '@/lib/legal-forms';
import { Field as AField } from '@/components/form/field';
import { Card, DETAIL_PANE, DetailBody, DetailHeader, HeaderAction } from '@/components/erp/detail-frame';
import { KtDate, KtField, KtSelect } from '@/components/form/kt-section';
import { AddressBook } from '@/components/erp/address-book';
import { CompanyField } from '@/components/erp/company-field';
import { LANGUAGES, type Language } from '@/components/erp/user-detail';
import { useMapsApiKey } from '@/lib/use-maps-key';
import { ErrorText } from '@/components/erp/hints';
import { Segmented } from '@/components/erp/controls';
import { OWN_OPTIONS } from '@/components/erp/organization-detail';
import type { AddressEntry, CompanySettings, CompanyRef, UserProfile, UserRole } from '@/types';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';
import { ROLES } from '@/lib/vocab';
import { ROLE_CFG, isStaff } from '@/lib/record-status';

/**
 * ►►► **Eine Person anlegen – dieselbe Seite wie danach** (T3, Inhaber 06.12.2026). ◄◄◄
 *
 * Dieselben Abschnitte wie am Datensatz (`user-detail.ProfileForm`): Person · Adressen · Firma
 * (mit dem Geschäftskonto) · Rolle. Pflicht ist, was immer Pflicht ist (Vorname, Nachname,
 * E-Mail); alles andere ist freiwillig und kommt mit «Anlegen» in EINEM Aufruf mit
 * (`people.create_person`, die Anschriften über `address_book.add`). Bis dahin lebt der Entwurf
 * im Browser – erst dann entstehen Objektnummer und Datensatz. Ein Vorschlag der KI füllt alles
 * vor; jedes Feld bleibt änderbar. Personal-Rollen vergibt nur ein Admin.
 */
export function NewPerson({ isAdmin, initial, proposal, onSaved, onBack }: {
  isAdmin: boolean; onSaved: (u: UserProfile) => void; onBack: () => void;
  /** Vorausgefüllt aus einem Vorschlag («Entwurf öffnen») – Spaltennamen wie die API. */
  initial?: Record<string, string> | null;
  /** Der ganze Vorschlag – für die Anschriften (eine Liste, kein Text). */
  proposal?: Record<string, unknown> | null;
}) {
  const [first, setFirst] = useState(initial?.first_name ?? '');
  const [last, setLast] = useState(initial?.last_name ?? '');
  const [email, setEmail] = useState(initial?.email ?? '');
  const [phone, setPhone] = useState(initial?.phone ?? '');
  const [born, setBorn] = useState(initial?.date_of_birth ?? '');
  const [language, setLanguage] = useState<Language>(
    (initial?.language && initial.language in LANGUAGES ? initial.language : 'de') as Language);
  // Rolle und Firma kommen mit, wenn der Vorschlag sie nennt – Personal-Rollen nur für einen Admin.
  const [role, setRole] = useState<UserRole>(roleOf(initial?.role, isAdmin));
  const [company, setCompany] = useState<CompanyRef | null>(null);
  const [companyId, setCompanyId] = useState<number | null>(
    Number(initial?.company_object_id) > 0 ? Number(initial?.company_object_id) : null);
  const [addresses, setAddresses] = useState<AddressEntry[]>(() => addressesOf(proposal));
  const mapsKey = useMapsApiKey();
  const { busy, error, run } = useAction('Anlegen nicht möglich.');

  const missing = [!first.trim() && 'Vorname', !last.trim() && 'Nachname',
                   !email.trim() && 'E-Mail'].filter(Boolean) as string[];

  // Das Geschäftskonto gibt es nur mit Firma – wie am Datensatz.
  const sent = addresses.filter((a) => companyId != null || a.account !== 'business');
  const create = () => run(async () => onSaved(await api.createErpRecord({
    first_name: first, last_name: last, email, role, company_object_id: companyId,
    phone: phone.trim() || null, language, date_of_birth: born || null,
    addresses: sent.map(({ id: _id, ...a }) => a),
  })));

  const roles = ROLES.filter((r) => isAdmin || !isStaff(r))
    .map((r) => ({ value: r, label: ROLE_CFG[r].label }));
  const title = `${first} ${last}`.trim();
  const book = { owner: null, loginEmail: email, mapsKey, cards: true, draft: setAddresses, addresses };

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="user" title={title || null} placeholder="Neue Person"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        onBack={onBack}
        actions={<HeaderAction label="Anlegen" disabled={busy || missing.length > 0}
          hint={missing.length ? `Es fehlt: ${missing.join(', ')}.` : undefined}
          onClick={() => void create()} />}
        right={<button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onBack}>Abbrechen</button>} />
      <div style={DETAIL_PANE}>
        <DetailBody>
          {error && <ErrorText msg={error} />}
          <Card title="Person">
            <div className="kt-grid2">
              <KtField name="first_name" label="Vorname *" value={first} onChange={setFirst} placeholder="Max" />
              <KtField name="last_name" label="Nachname *" value={last} onChange={setLast} placeholder="Muster" />
              <KtField name="phone" label="Telefon" type="tel" value={phone} onChange={setPhone}
                placeholder="+41 44 000 00 00" />
              <KtDate id="born-new" name="date_of_birth" label="Geburtsdatum" value={born} onChange={setBorn} />
              <KtField name="email" label="E-Mail *" type="email" value={email} onChange={setEmail}
                placeholder="max.muster@firma.ch" />
              <KtSelect name="language" label="Sprache" value={language}
                onChange={(x) => setLanguage(x as Language)}
                options={(Object.keys(LANGUAGES) as Language[]).map((l) => ({ value: l, label: LANGUAGES[l] }))} />
            </div>
          </Card>
          <Card title="Adressen">
            <AddressBook {...book} account="private" />
          </Card>
          <Card title="Firma">
            <CompanyField company={company && company.object_id === companyId ? company : null} search look="kt"
              country={addresses[0]?.country}
              onLink={async (id) => {
                setCompanyId(id);
                setCompany(id == null ? null : (await api.searchCompanies(String(id)))
                  .find((c) => c.object_id === id) ?? null);
              }} />
            {companyId != null && <AddressBook {...book} account="business" />}
          </Card>
          <Card title="Rolle">
            <KtSelect name="role" label="Rolle" value={role} onChange={(x) => setRole(x as UserRole)} options={roles} />
          </Card>
        </DetailBody>
      </div>
    </div>
  );
}

/** Die Anschriften aus einem Vorschlag – dieselbe Form wie im Adressbuch (`AddressIn`). */
function addressesOf(proposal: Record<string, unknown> | null | undefined): AddressEntry[] {
  const raw = Array.isArray(proposal?.addresses) ? proposal.addresses : [];
  return raw.filter((a): a is Record<string, unknown> => !!a && typeof a === 'object')
    .map((a, i) => ({
      id: -1 - i, account: a.account === 'business' ? 'business' : 'private',
      street1: String(a.street1 ?? ''), street2: a.street2 ? String(a.street2) : null,
      zip: String(a.zip ?? ''), city: String(a.city ?? ''), region: a.region ? String(a.region) : null,
      country: String(a.country ?? 'CH'), email: a.email ? String(a.email) : null,
      is_default_billing: !!a.is_default_billing, is_default_delivery: !!a.is_default_delivery,
    }));
}

/** Die Rolle aus einem Vorschlag – nur eine, die es gibt und die diese Person vergeben darf. */
function roleOf(raw: string | undefined, isAdmin: boolean): UserRole {
  const known = ROLES.find((r) => r === raw) ?? 'user';
  return isStaff(known) && !isAdmin ? 'user' : known;
}

/**
 * ►►► **Eine Firma anlegen** – Kunde, Lieferant oder (nur Admin) eine unserer
 * Gesellschaften. ◄◄◄ Name und Rechtsform sind Pflicht: «Muster» ist keine Rechtsperson,
 * «Muster AG» ist eine. Alles Weitere pflegt man danach an ihrem Datensatz.
 */
export function NewCompany({ isAdmin, initial, onSaved, onBack }: {
  isAdmin: boolean; onSaved: (c: CompanySettings) => void; onBack: () => void;
  /** Vorausgefüllt aus einem Vorschlag («Entwurf öffnen») – Spaltennamen wie die API. */
  initial?: Record<string, string> | null;
}) {
  const [name, setName] = useState(initial?.company_name ?? '');
  const [form, setForm] = useState(initial?.legal_form ?? '');
  const [uid, setUid] = useState(initial?.uid_number ?? '');
  const [own, setOwn] = useState(false);
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const forms = legalForms('CH');
  const missing = [!name.trim() && 'Firmenname', !form.trim() && 'Rechtsform']
    .filter(Boolean) as string[];

  const create = () => run(async () => onSaved(await api.createCompany({
    company_name: name.trim(), legal_form: form.trim(), uid_number: uid.trim() || null, is_own: own,
  })));

  return (
    <div className="flex-1 overflow-y-auto">
      <DetailHeader type="organization" title={name.trim() || null} placeholder="Neue Firma"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        onBack={onBack}
        actions={<HeaderAction label="Anlegen" disabled={busy || missing.length > 0}
          hint={missing.length ? `Es fehlt: ${missing.join(', ')}.` : undefined}
          onClick={() => void create()} />}
        right={<button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onBack}>Abbrechen</button>} />
      <div style={DETAIL_PANE}>
      <DetailBody>
        <Card title="Firma">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <AField name="company_name" label="Firmenname" value={name} onChange={setName} required placeholder="Muster" />
            <div>
              <AField name="legal_form" label="Rechtsform" value={form} onChange={setForm} required list="new-company-forms"
                placeholder={forms[0] ?? 'AG'} />
              <datalist id="new-company-forms">
                {forms.map((f) => <option key={f} value={f} />)}
              </datalist>
            </div>
            <AField name="uid_number" label="UID-Nummer" value={uid} onChange={setUid} placeholder="CHE-123.456.789" />
            {/* Vorgewählt: extern. «Eigen» setzt nur ein Admin. */}
            <Segmented value={own ? 'own' : 'foreign'} disabled={!isAdmin}
              tip={isAdmin ? undefined : 'Eine eigene Gesellschaft legt nur ein Admin an.'}
              onChange={(v) => setOwn(v === 'own')} options={OWN_OPTIONS} />
          </div>
          {error && <ErrorText msg={error} />}
        </Card>
      </DetailBody>
      </div>
    </div>
  );
}
