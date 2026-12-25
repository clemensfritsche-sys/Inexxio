'use client';

import { useCallback, useState } from 'react';
import { BriefcaseBusiness, Building2, LayoutDashboard, MapPin, UserRound } from 'lucide-react';
import { api } from '@/lib/api';
import { Card, DetailBody, TILES_PANE, DetailHeader, HeaderAction, TileRow, TileStack } from '@/components/erp/detail-frame';
import { DayField, Field, SelectField } from '@/components/form/field';
import { AddressBook, addressGaps } from '@/components/erp/address-book';
import { CompanyField, CompanyFields, namesCompany } from '@/components/erp/company-field';
import { Segmented } from '@/components/erp/controls';
import { LANGUAGES, type Language } from '@/lib/languages';
import { Who, userInitials } from '@/components/erp/user-overview';
import { useMapsApiKey } from '@/lib/use-maps-key';
import { ErrorText } from '@/components/erp/hints';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { leftOver, type Proposal } from '@/lib/proposal';
import { CompanyIdentity } from '@/components/erp/organization-detail';
import type { AddressEntry, AddressInput, CompanySettings, CompanyRef, NewCompany as NamedCompany, UserProfile, UserRole } from '@/types';
import { refusalOf, useAction, type Refusal } from '@/lib/use-action';
import { NOTHING, today } from '@/lib/when';
import { ROLES } from '@/lib/vocab';
import { ROLE_CFG, isStaff } from '@/lib/record-status';

/**
 * ►►► **Eine Person anlegen – dieselbe Seite wie danach** (T3, Inhaber 06.12.2026). ◄◄◄
 *
 * Dieselben Abschnitte wie am Datensatz (`user-detail.ProfileForm`): Person · Adressen · Firma
 * (mit dem Geschäftskonto) · Rolle. Pflicht ist, was immer Pflicht ist (Vorname, Nachname und
 * eine E-Mail, ohne sie ein Telefon oder eine Anschrift; Personal immer eine E-Mail); alles andere ist freiwillig und kommt mit «Anlegen» in EINEM Aufruf mit
 * (`people.create_person`, die Anschriften über `address_book.add`). Bis dahin lebt der Entwurf
 * im Browser – erst dann entstehen Objektnummer und Datensatz. Ein Vorschlag der KI füllt alles
 * vor; jedes Feld bleibt änderbar. Personal-Rollen vergibt nur ein Admin.
 */
export function NewPerson({ isAdmin, initial, proposal, onSaved }: {
  isAdmin: boolean; onSaved: (u: UserProfile) => void;
  /** Vorausgefüllt aus einem Vorschlag («Entwurf öffnen») – Spaltennamen wie die API. */
  initial?: Record<string, string> | null;
  /** Der ganze Vorschlag – für die Anschriften (eine Liste, kein Text) und was hier keinen Platz hat. */
  proposal?: Proposal | null;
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
  /** Eine Firma, die es noch nicht gibt: sie entsteht mit der Person, in einem Schritt (`sites.resolve`). */
  const [firm, setFirm] = useState<NamedCompany | null>(() => firmOf(proposal?.body));
  const withFirm = firm != null || companyId != null;
  const [addresses, setAddresses] = useState<AddressEntry[]>(() => addressesOf(proposal?.body));
  // Was in einer offenen Maske schon steht, aber noch keine Zeile ist (`AddressBook.typing`) – es geht mit.
  const [typed, setTyped] = useState<Partial<Record<'private' | 'business', AddressInput | null>>>({});
  const typing = useCallback((key: 'private' | 'business', input: AddressInput | null) =>
    setTyped((now) => ({ ...now, [key]: input })), []);
  const mapsKey = useMapsApiKey();
  const [refusal, setRefusal] = useState<Refusal>(null);
  const { busy, run } = useAction('Anlegen nicht möglich.');
  const at = (field: string) => (refusal?.field === field ? refusal.msg : null);
  const twin = at('sure');

  // Das Geschäftskonto gibt es nur mit Firma – wie am Datensatz. Eine leere Anschrift ist keine.
  const sent = [...addresses.map(({ id: _id, ...a }): AddressInput => a), typed.private, typed.business]
    .filter((a): a is AddressInput => !!a && (withFirm || a.account !== 'business')
      && !!(a.street1?.trim() || addressGaps(a).length));
  const missing = [!first.trim() && 'Vorname', !last.trim() && 'Nachname',
                   !email.trim() && (isStaff(role) ? 'E-Mail' : !phone.trim() && !sent.length && 'E-Mail (oder Telefon oder Adresse)'),
                   firm && !namesCompany(firm) && 'Firmenname und Rechtsform (oder UID)', ...sent.flatMap((a) => addressGaps(a).map((g) => `${g} der Adresse`))]
    .filter(Boolean) as string[];
  const create = (sure = false) => { setRefusal(null); return run(async () => onSaved(await api.createErpRecord({
    first_name: first, last_name: last, email: email.trim() || null, role, company_object_id: firm ? null : companyId, new_company: firm ? namedOf(firm) : null,
    phone: phone.trim() || null, language, date_of_birth: born || null,
    addresses: sent, sure,
  })), (e) => setRefusal(refusalOf(e, 'Anlegen nicht möglich.'))); };

  const roles = ROLES.filter((r) => isAdmin || !isStaff(r))
    .map((r) => ({ value: r, label: ROLE_CFG[r].label }));
  const title = `${first} ${last}`.trim();
  // Die Sprache und die Rolle nur, wenn sie wirklich übernommen sind; eine Geschäftsadresse gibt es nur mit Firma.
  const lost = leftOver(proposal, ['first_name', 'last_name', 'email', 'phone', 'date_of_birth', 'addresses',
    ...(!initial?.language || initial.language in LANGUAGES ? ['language'] : []),
    ...(!initial?.role || roleOf(initial.role, isAdmin) === initial.role ? ['role'] : []),
    ...(firmOf(proposal?.body) ? ['new_company'] : []),
    ...(Number(initial?.company_object_id) > 0 ? ['company_object_id'] : [])]);
  if (proposal && !withFirm && addresses.some((a) => a.account === 'business')) {
    lost.push('Geschäftsadresse (sie braucht eine Firma)');
  }
  const book = { owner: null, loginEmail: email, mapsKey, draft: setAddresses, typing, addresses };

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="user" title={title || null} placeholder="Neue Person"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        actions={<HeaderAction label="Anlegen" disabled={busy || missing.length > 0}
          hint={missing.length ? `Es fehlt: ${missing.join(', ')}.` : undefined}
          onClick={() => void create()} />} />
      <div style={TILES_PANE}>
        <DetailBody tiles>
          {refusal && !twin && !at('email') && !at('phone') && <ErrorText msg={refusal.msg} />}
          {twin && (
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
              <ErrorText msg={twin} />
              <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy} onClick={() => void create(true)}>Trotzdem anlegen</button>
            </div>
          )}
          <ProposalLeft items={lost} missing={missing} />
          <TileRow cols="5-7">
            <DraftOverview name={title} email={email} role={role} missing={missing} />
            <Card title="Person" icon={UserRound}>
              <div className="kt-grid2">
                <Field name="first_name" label="Vorname" required value={first} onChange={setFirst} placeholder="Max" />
                <Field name="last_name" label="Nachname" required value={last} onChange={setLast} placeholder="Muster" />
                <Field name="phone" label="Telefon" type="tel" value={phone} onChange={setPhone} error={at('phone')}
                  placeholder="+41 44 000 00 00" />
                <DayField name="date_of_birth" label="Geburtsdatum" value={born} onChange={setBorn} max={today()} />
                <Field name="email" label="E-Mail" required={isStaff(role)} type="email" value={email} onChange={setEmail}
                  placeholder="max.muster@firma.ch" error={at('email')}
                  info="Ohne E-Mail: keine Anmeldung und keine Mail, Papiere werden gedruckt. Dann braucht es ein Telefon oder eine Adresse." />
                <SelectField name="language" label="Sprache" value={language}
                  onChange={(x) => setLanguage(x as Language)}
                  options={(Object.keys(LANGUAGES) as Language[]).map((l) => ({ value: l, label: LANGUAGES[l] }))} />
              </div>
            </Card>
          </TileRow>
          <TileRow cols="6-6">
            <Card title="Adressen" icon={MapPin}>
              <AddressBook {...book} account="private" />
            </Card>
            <TileStack>
              <Card title="Firma" icon={Building2}>
                <Segmented value={firm ? 'new' : 'pick'} onChange={(v) => setFirm(v === 'new' ? firm ?? NO_FIRM : null)}
                  options={[{ value: 'pick', label: 'Bestehende oder keine' }, { value: 'new', label: 'Neue Firma' }]} />
                {firm ? <CompanyFields draft={firm} onChange={setFirm} country={addresses[0]?.country} />
                  : <CompanyField company={company && company.object_id === companyId ? company : null} search
                  country={addresses[0]?.country}
                  onLink={async (id) => {
                    setCompanyId(id);
                    setCompany(id == null ? null : (await api.searchCompanies(String(id)))
                      .find((c) => c.object_id === id) ?? null);
                  }} />}
                {withFirm && <AddressBook {...book} account="business" />}
              </Card>
              <Card title="Rolle" icon={BriefcaseBusiness}>
                <SelectField name="role" label="Rolle" value={role} onChange={(x) => setRole(x as UserRole)} options={roles} />
              </Card>
            </TileStack>
          </TileRow>
        </DetailBody>
      </div>
    </div>
  );
}

/** Der Überblick des Entwurfs: wer es wird und was bis «Anlegen» noch fehlt – am Handy gibt es keinen Hover am Knopf. */
function DraftOverview({ name, email, role, missing }: {
  name: string; email: string; role: UserRole; missing: string[];
}) {
  return (
    <Card title="Überblick" icon={LayoutDashboard} dark>
      <Who initials={name || email ? userInitials(name, email) : '?'} title={name || 'Neue Person'} sub={ROLE_CFG[role].label} />
      <div className="erp-nums">
        <div><span className="erp-big">{missing.length || 'Bereit'}</span>
          <span className="erp-lab">{missing.length ? `${missing.length === 1 ? 'Angabe fehlt' : 'Angaben fehlen'} noch: ${missing.join(', ')}` : 'zum Anlegen'}</span></div>
      </div>
    </Card>
  );
}

const NO_FIRM: NamedCompany = { company_name: '', legal_form: '', uid_number: '' };
const namedOf = (c: NamedCompany): NamedCompany => ({ company_name: (c.company_name ?? '').trim(),
  legal_form: (c.legal_form ?? '').trim(), uid_number: c.uid_number?.trim() || null });

/** Die neue Firma aus einem Vorschlag – oder `null`. */
function firmOf(body: Record<string, unknown> | null | undefined): NamedCompany | null {
  const c = body?.new_company;
  if (!c || typeof c !== 'object') return null;
  const said = c as Record<string, unknown>;
  const at = (k: string) => (typeof said[k] === 'string' ? said[k] as string : '');
  return { company_name: at('company_name'), legal_form: at('legal_form'), uid_number: at('uid_number') };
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
export function NewCompany({ isAdmin, initial, proposal, onSaved }: {
  isAdmin: boolean; onSaved: (c: CompanySettings) => void;
  /** Vorausgefüllt aus einem Vorschlag («Entwurf öffnen») – Spaltennamen wie die API. */
  initial?: Record<string, string> | null;
  proposal?: Proposal | null;
}) {
  const [name, setName] = useState(initial?.company_name ?? '');
  const [form, setForm] = useState(initial?.legal_form ?? '');
  const [uid, setUid] = useState(initial?.uid_number ?? '');
  const [own, setOwn] = useState(isAdmin && initial?.is_own === 'true');
  const { busy, error, run } = useAction('Anlegen nicht möglich.');
  const missing = [!name.trim() && 'Firmenname', !form.trim() && 'Rechtsform']
    .filter(Boolean) as string[];

  // Eine unserer Gesellschaften legt nur ein Admin an.
  const lost = leftOver(proposal, ['company_name', 'legal_form', 'uid_number',
    ...(isAdmin || initial?.is_own !== 'true' ? ['is_own'] : [])]);
  const create = () => run(async () => onSaved(await api.createCompany({
    company_name: name.trim(), legal_form: form.trim(), uid_number: uid.trim() || null, is_own: own,
  })));

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="organization" title={name.trim() || null} placeholder="Neue Firma"
        objectIdText={NOTHING} objectIdHint="Die Objektnummer entsteht beim Anlegen."
        actions={<HeaderAction label="Anlegen" disabled={busy || missing.length > 0}
          hint={missing.length ? `Es fehlt: ${missing.join(', ')}.` : undefined}
          onClick={() => void create()} />} />
      <div style={TILES_PANE}>
        <DetailBody tiles>
          <ProposalLeft items={lost} missing={missing} />
          {/* Derselbe Abschnitt wie am Datensatz (`CompanyIdentity`) – alles Weitere danach dort. */}
          <Card title="Allgemeine Angaben">
            <CompanyIdentity isAdmin={isAdmin} own={own} onOwn={setOwn}
              name={name} onName={setName} legalForm={form} onLegalForm={setForm}
              uid={uid} onUid={setUid} />
            {error && <ErrorText msg={error} />}
          </Card>
        </DetailBody>
      </div>
    </div>
  );
}
