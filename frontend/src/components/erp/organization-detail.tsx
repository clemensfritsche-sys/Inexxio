'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Ban, Building2, CreditCard, Globe, Map as MapIcon, Pencil, Phone, RotateCcw, Star, Users } from 'lucide-react';
import { Communication } from '@/components/erp/communication';
import { RestMails } from '@/components/erp/communication/rest';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import type { CompanySettings, CompanySettingsUpdate, Todo } from '@/types';
import { CallLink, DetailBody, Card, RecordPane, DetailHeader, ReadField, SectionSep, TileRow, TileStack, WhenSeen } from '@/components/erp/detail-frame';
import { HistoryCard } from '@/components/erp/history';
import { Pinned } from '@/components/erp/pinned';
import { CompanyShop } from '@/components/erp/company-shop';
import { Segmented } from '@/components/erp/controls';
import { DocumentTiles } from '@/components/erp/documents';
import { LegalTexts } from '@/components/erp/legal-texts';
import { CompanyBooks } from '@/components/erp/company-books';
import { CompanyFinish } from '@/components/erp/company-finish';
import { CompanyLedger } from './company-ledger';
import { CompanyOverview, Initials } from '@/components/erp/company-overview';
import { CompanyVat } from '@/components/erp/company-vat';
import { PartyOrders } from '@/components/erp/party-orders';
import { Deadlines } from '@/components/erp/deadlines';
import { AllLogins, CompanyLogins } from '@/components/erp/logins';
import { CompanyTime } from '@/components/erp/time/company-time';
import { PayRates } from '@/components/erp/pay/pay-rates';
import { PayRun } from '@/components/erp/pay/pay-run';
import { PayYearEnd } from '@/components/erp/pay/pay-year';
import { sectionItems } from '@/lib/todo';
import { organizationStatus } from '@/lib/record-status';
import { organizationName } from '@/lib/record-name';
import { AddressField, type Address, hasAddress, toIso2 } from '@/components/erp/address-field';
import { legalForms } from '@/lib/legal-forms';
import { useMapsApiKey } from '@/lib/use-maps-key';
import { Field, SelectField } from '@/components/form/field';
import { changesSince } from '@/lib/open-saves';
import { useAutosaveValue } from '@/lib/use-autosave';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { TerritoryMap } from '@/components/erp/territory-map';
import { ObjId } from '@/components/erp/obj-id';
import { HeldInquiries } from '@/components/erp/held-inquiries';
import { useAction } from '@/lib/use-action';
import { NOTHING } from '@/lib/when';
import { nn } from '@/lib/utils';
import { COMPANY_COUNTRIES, COUNTRY_CURRENCY, TAX_IDS, TAX_IDS_DEFAULT, lookup } from '@/lib/vocab';
import dynamic from 'next/dynamic';
import { DetailSkeleton } from '@/components/erp/skeleton';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { IdentText } from '@/components/erp/ident-text';
import { IbanField } from '@/components/erp/iban-field';

// Die Statistik lädt erst, wenn der Reiter offen ist (Karte und Diagramme).
const SiteStats = dynamic(() => import('@/components/erp/site-stats').then((m) => m.SiteStats),
  { loading: () => <DetailSkeleton /> });

// Das Land als Klarname (`toIso2` in address-field.tsx); breiter als bei einer Personenadresse.
// Generiert (`lib/vocab`, `domain/countries`) – wie Währung und Steuerkennungen je Land.
const COMPANY_COUNTRY_OPTIONS: [string, string][] = COMPANY_COUNTRIES.map((c) => [c.name, c.name]);

const CURRENCIES = ['CHF', 'EUR', 'USD', 'GBP'];

/** Die Art einer Firma – ein Schieber, keine Auswahlliste (zwei Werte sieht man). */
const OWN_OPTIONS = [{ value: 'foreign', label: 'Extern' }, { value: 'own', label: 'Eigen' }];

/** Die Währung zum Land – nur ein Vorschlag beim Länderwechsel (`sites.currency_for_country`). */
function suggestCurrency(country: string | undefined): string | undefined {
  return lookup(COUNTRY_CURRENCY, toIso2(country));
}

/** **Steuerliche Kennungen je Land** – gefragt wird nur, was es dort gibt (`vat: null` =
 *  keine MWST, das Feld entfällt). Kein Eintrag → Steuernummer, USt-Nummer optional. */
type TaxIds = (typeof TAX_IDS)[keyof typeof TAX_IDS] | typeof TAX_IDS_DEFAULT;
function taxIds(country: string | undefined): TaxIds {
  return lookup(TAX_IDS, toIso2(country)) ?? TAX_IDS_DEFAULT;
}

/** «Musterstrasse 12» → ('Musterstrasse', '12') – das Unternehmen führt beides getrennt. */
function splitStreet(line: string): [string, string] {
  const m = line.trim().match(/^(.*?)[\s,]+(\d+[a-zA-Z]?)$/);
  return m ? [m[1].trim(), m[2]] : [line.trim(), ''];
}


/**
 * ►►► **Wer die Firma ist – EIN Baustein für Anlegen und Datensatz.** ◄◄◄ Extern ↔ Eigen, Name,
 * Rechtsform, UID: dieselben Felder in derselben Form, ob die Firma erst entsteht (`NewCompany`)
 * oder schon da ist (`OrganizationDetail`). So kann die Anlegemaske nicht vom Datensatz abweichen.
 */
export function CompanyIdentity({ country, isAdmin, ownBusy, onEnter, name, onName, legalForm, onLegalForm,
  uid, onUid, own, onOwn, extra }: {
  country?: string; isAdmin: boolean; ownBusy?: boolean; onEnter?: () => void;
  name: string; onName: (v: string) => void; legalForm: string; onLegalForm: (v: string) => void;
  uid: string; onUid: (v: string) => void; own: boolean; onOwn: (own: boolean) => void;
  /** Weiteres neben der UID (die MWST-Nummer einer eigenen Gesellschaft). */
  extra?: React.ReactNode;
}) {
  const forms = legalForms(country);
  const ids = taxIds(country);
  return (
    <>
      {/* «Extern ↔ Eigen» – eine Admin-Entscheidung; alle anderen sehen sie gesperrt. */}
      <Segmented value={own ? 'own' : 'foreign'} disabled={!isAdmin || ownBusy}
        tip={isAdmin ? undefined : 'Ob eine Firma eine unserer Gesellschaften ist, legt ein Admin fest.'}
        onChange={(v) => onOwn(v === 'own')} options={OWN_OPTIONS} />
      <Field name="company_name" label="Unternehmensname" value={name} onChange={onName}
        placeholder="INEXXIO" required onEnter={onEnter} />
      {/* Rechtsform: Freitext mit Vorschlägen aus dem Land. */}
      <Field name="legal_form" label="Rechtsform" value={legalForm} onChange={onLegalForm}
        placeholder={forms[0] ?? 'AG'} required onEnter={onEnter} list="legal-forms" />
      <datalist id="legal-forms">
        {forms.map((f) => <option key={f} value={f} />)}
      </datalist>
      {/* Die Kennungen gehören zur Rechtsperson – gefragt wird, was es im Land gibt. */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field name="uid_number" label={ids.uid.label} value={uid} onChange={onUid}
          placeholder={ids.uid.example} required={own} onEnter={onEnter} />
        {extra}
      </div>
    </>
  );
}

/** Das Formular – nur die Felder, die es noch gibt (alles String, wie im Konto). */
interface OrgForm {
  company_name: string;
  legal_form: string;
  street: string;
  street_nr: string;
  zip_code: string;
  city: string;
  country: string;
  currency: string;
  uid_number: string;
  vat_number: string;
  phone: string;
  opening_hours: string;
  maps_url: string;
  iban: string;
}

function buildForm(s: CompanySettings): OrgForm {
  return {
    company_name: s.company_name ?? '',
    legal_form: s.legal_form ?? '',
    street: s.street ?? '',
    street_nr: s.street_nr ?? '',
    zip_code: s.zip_code ?? '',
    city: s.city ?? '',
    country: s.country || 'Schweiz',
    currency: s.currency || 'CHF',
    uid_number: s.uid_number ?? '',
    vat_number: s.vat_number ?? '',
    phone: s.phone ?? '',
    opening_hours: s.opening_hours ?? '',
    maps_url: s.maps_url ?? '',
    iban: s.iban ?? '',
  };
}

/** Form → Update-Payload. Auch leer gesendet – sonst ginge ein absichtliches Löschen verloren. */
function mapUpdate(v: OrgForm, own: boolean): CompanySettingsUpdate {
  // ►►► **Eine fremde Firma ist ihre Identität** – Name, Rechtsform, UID (`sites.EXTERNAL_FIELDS`).
  const identity = { company_name: v.company_name.trim(), legal_form: nn(v.legal_form), uid_number: nn(v.uid_number) };
  return !own ? identity : {
    ...identity,
    street: v.street, street_nr: nn(v.street_nr),
    zip_code: v.zip_code, city: v.city, country: v.country,
    vat_number: nn(v.vat_number), phone: nn(v.phone),
    opening_hours: nn(v.opening_hours), maps_url: nn(v.maps_url),
    iban: nn(v.iban), currency: v.currency,
  };
}

/**
 * Detailansicht eines **Unternehmens** – EIN Formular, EIN Auto-Save, für JEDE Gesellschaft
 * derselbe Feldsatz (kein «Hauptsitz»). **Wenige Felder, dafür Pflicht**: nur was ein Beleg,
 * das Impressum oder eine Regel nennt; die Währung folgt dem Land, die Website dem Deployment.
 */
export function OrganizationDetail({ record, isAdmin, todo }: {
  record: CompanySettings;
  /** Was zu tun ist – die Zahl am Symbol (fehlende Feiertage). */
  todo?: Todo | null;
  /** Eine **eigene** Gesellschaft ändert nur ein Admin; eine fremde jedes Personal. */
  isAdmin: boolean;
}) {
  // ►►► **Der Datensatz ist eine Query, das Formular nicht** – es wird EINMAL befüllt; ein
  // anderer Datensatz ist ein neues Bauteil (`key`). ◄◄◄
  const qc = useQueryClient();
  const objectId = record.object_id ?? 0;
  const base = useQuery({
    queryKey: qk.company(objectId),
    queryFn: ({ signal }) => api.getCompany(objectId, { signal }),
    initialData: record,
    enabled: record.object_id != null,
    meta: { what: 'Gesellschaft' },
  }).data;
  const setBase = (c: CompanySettings) => qc.setQueryData(qk.company(objectId), c);
  const [form, setForm] = useState<OrgForm>(() => buildForm(record));
  // Verglichen wird mit dem ganzen Feldsatz – «eigen» lässt sich hier umschalten.
  const [save] = useState(() => changesSince(mapUpdate(buildForm(record), true)));
  // Eigen ↔ fremd, Betreiber, Schliessen: eine Handlung zur Zeit, ein Satz bei einem Fehler.
  const { busy: opBusy, error: opError, run } = useAction('Nicht möglich');
  const [currencyOpen, setCurrencyOpen] = useState(false);
  const mapsKey = useMapsApiKey();

  const isOperator = !!base.is_operator;
  // ►►► **Eigen oder fremd** – Bank, Währung, Gebiete und Betreiber nur bei einer eigenen.
  const own = !!base.is_own;
  const canEdit = isAdmin || !own;

  const { status, errorMsg, saveNow } = useAutosaveValue(
    form,
    async (v) => {
      if (record.object_id == null || !canEdit) return;
      // Ein leerer Name wird nicht gesendet (das Feld markiert ihn als fehlend).
      if (!v.company_name.trim()) return;
      const id = record.object_id;
      await save(mapUpdate(v, own), async (changed) => { setBase(await api.updateCompany(id, changed)); });
    },
  );

  const str = (k: keyof OrgForm) => (val: string) => setForm((p) => ({ ...p, [k]: val }));

  // Die Adresse ist EIN Feld; Strasse/Nummer werden getrennt, die Währung vorgeschlagen.
  function applyCompanyAddress(a: Address) {
    const [street, nr] = splitStreet(a.street);
    const suggested = suggestCurrency(a.country);
    setForm((prev) => ({
      ...prev, street, street_nr: nr, zip_code: a.zip, city: a.city, country: a.country,
      ...(suggested ? { currency: suggested } : {}),
    }));
  }

  /** «Eigenes Unternehmen» umschalten – nur ein Admin; der Dienst weist ab, wo etwas
   *  daran hängt (Betreiber, Personal). */
  const apply = (call: (id: number) => Promise<CompanySettings>) => {
    const id = record.object_id;
    if (id == null) return;
    return run(async () => {
      const updated = await call(id);
      // Die Liste lädt `lib/use-feed` nach (`DATA_CHANGED`) – ein früherer Betreiber verliert so
      // seinen Titel.
      setBase(updated);
    });
  };
  const setOwn = (next: boolean) => apply((id) => api.updateCompany(id, { is_own: next }));

  /** Diese Gesellschaft zum Betreiber der Website machen (genau eine trägt den Titel). */
  const makeOperator = () => apply((id) => api.setCompanyOperator(id));

  /** Schliessen ↔ wieder öffnen – ein Klick, umkehrbar (keine Rückfrage nötig). */
  const toggleClosed = () => apply((id) => (base.is_active === false
    ? api.reopenCompany(id) : api.deactivateCompany(id)));

  const address: Address = {
    street: [form.street, form.street_nr].filter(Boolean).join(' '),
    zip: form.zip_code, city: form.city, country: form.country,
  };
  const ids = taxIds(form.country);
  const derivedCurrency = suggestCurrency(form.country);
  const legal = own && record.object_id != null && (
    <LegalTexts company={record.object_id} isAdmin={isAdmin} updates={record.legal_updates ?? {}} />
  );
  /** **Wer gehört zu dieser Firma?** – abgeleitet aus der Zuordnung an der Person; gepflegt wird sie dort. An einer fremden
   *  Firma steht die Kachel neben den Stammdaten, an einer eigenen in voller Breite. */
  const people = (
    <Card title="Personen" icon={Users} jump wide>
      {(base.people ?? []).length === 0 ? <Quiet>Keine Personen zugeordnet.</Quiet> : (
        <div className="erp-cells" style={{ '--cell': '260px' } as React.CSSProperties}>
          {(base.people ?? []).map((p) => (
            <div key={p.object_id} className="erp-cell">
              <Initials name={p.name || p.email || '?'} />
              <div><b>{p.name}</b><small style={{ overflowWrap: 'anywhere' }}>{p.email}</small><small><ObjId value={p.object_id} /></small></div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
  const saveIndicator = <SaveStatusIndicator status={status} errorMsg={errorMsg} />;

  return (
    <div className="flex flex-col h-full">
      <DetailHeader
        // Der Name trägt die Rechtsform – fertig vom Server (`sites.legal_name`).
        type="organization" title={organizationName(base)}
        objectId={record.object_id} todo={todo}
        // Der Zustand, nicht der Typ: Freigegeben · Inaktiv.
        status={organizationStatus(record)}
        // **Betreiber der Website: ein Stern in der Kopfzeile** – eine Rolle, keine Angabe.
        // Gesetzt: Tatsache; nicht gesetzt: leiser Knopf.
        actions={<>
          {!own && <CallLink phone={base.phone} />}
          {own && isAdmin && (isOperator ? (
            <span className="erp-idbtn erp-idbtn-flag" data-tip="Betreiber der Website – nennt das Impressum und trägt die Systemkonfiguration"
              data-tip-pos="bottom" style={{ cursor: 'default' }}>
              <Star size={14} fill="currentColor" />
            </span>
          ) : (
            <button className="erp-idbtn" data-tip={opBusy ? 'Wird gesetzt…' : 'Als Betreiber der Website festlegen'}
              data-tip-pos="bottom" aria-label="Als Betreiber der Website festlegen"
              onClick={makeOperator} disabled={opBusy}>
              <Star size={14} />
            </button>
          ))}
          {/* Schliessen ↔ öffnen, ohne Rückfrage; nicht am Betreiber (die Website braucht ihn). */}
          {!isOperator && canEdit && (base.is_active === false ? (
            <button className="erp-idbtn"
              data-tip="Unternehmen wieder öffnen" data-tip-pos="bottom"
              aria-label="Unternehmen wieder öffnen"
              onClick={toggleClosed} disabled={opBusy}>
              <RotateCcw size={14} />
            </button>
          ) : (
            <button className="erp-idbtn erp-idbtn-danger"
              data-tip="Unternehmen schliessen – lässt sich wieder öffnen" data-tip-pos="bottom"
              aria-label="Unternehmen schliessen"
              onClick={toggleClosed} disabled={opBusy}>
              <Ban size={14} />
            </button>
          ))}
        </>}
      />


      {/* ►►► **EINE Seite aus Kacheln** (Inhaber 23.12.2026): an einer eigenen Gesellschaft zuoberst, was zählt und was zu
          tun ist (`company-overview`), dann Verlauf, Stammdaten und die Bereiche; die Sprungleiste darüber, keine Reiter. */}
      <RecordPane tiles>
        <DetailBody tiles>
          {record.object_id != null && <Pinned objectId={record.object_id} />}
        {own && record.object_id != null && (
          <CompanyOverview company={record.object_id} currency={base.currency || 'CHF'} isAdmin={isAdmin} todo={todo} />
        )}
        {record.object_id != null && <CompanyHistory company={record.object_id} name={organizationName(base) ?? ""} own={own} />}
        {/* Es bestellt immer eine Person: bei genau einer ist «Für» vorbelegt, sonst wählt man sie im Entwurf. */}
        {!own && record.object_id != null && (
          <PartyOrders objectId={record.object_id} firm
            party={base.people?.length === 1 ? base.people[0].object_id : null} />
        )}
        <fieldset disabled={!canEdit} style={{ border: 0, padding: 0, margin: 0 }}>
          <TileRow cols="7-5">
          {/* ── 1. Firma ─────────────────────────────────────────────────────── */}
          <Card title="Firma" icon={Building2} right={saveIndicator} jump>
            <CompanyIdentity country={form.country} isAdmin={isAdmin} ownBusy={opBusy} onEnter={saveNow}
              name={form.company_name} onName={str('company_name')}
              legalForm={form.legal_form} onLegalForm={str('legal_form')}
              uid={form.uid_number} onUid={str('uid_number')}
              own={own} onOwn={(v) => void setOwn(v)}
              extra={own && ids.vat ? (
                <Field name="vat_number" label={ids.vat.label} value={form.vat_number} onChange={str('vat_number')}
                  placeholder={ids.vat.example} required onEnter={saveNow} />
              ) : null} />
            {/* Anschrift, Kontakt und Bank nur an einer EIGENEN Gesellschaft. */}
            {own && <div>
              <AddressField value={address} onChange={applyCompanyAddress} apiKey={mapsKey}
                countryOptions={COMPANY_COUNTRY_OPTIONS} label="Anschrift" required />
              {/* Ohne Anschrift bleibt eine Bewegung hierher innerbetrieblich (ADR 005). */}
              {!hasAddress(address) && (
                <p style={{ font: '500 12px var(--font-body)', color: 'var(--warning)', margin: '6px 0 0' }}>
                  Ohne Anschrift zählt eine Bewegung hierher als innerbetrieblich – kein Versand.
                </p>
              )}
            </div>}

            {/* Währung – abgeleitet aus dem Land; erst «Ändern» macht daraus ein Feld. */}
            {own && (currencyOpen ? (
              <SelectField name="currency" label="Währung" value={form.currency} onChange={str('currency')}
                options={CURRENCIES.map((c) => ({ value: c, label: c }))} />
            ) : (
              <div style={{ display: 'flex', alignItems: 'flex-end', gap: 10 }}>
                <ReadField label="Währung" value={<>
                  {form.currency}
                  {derivedCurrency === form.currency && (
                    <span style={{ font: '500 12px var(--font-body)', color: 'var(--fg-4)', marginLeft: 8 }}>
                      aus dem Land
                    </span>
                  )}
                </>} />
                <button type="button" onClick={() => setCurrencyOpen(true)}
                  style={{ marginLeft: 'auto', display: 'inline-flex', alignItems: 'center', gap: 4,
                           font: '600 12px var(--font-body)', color: 'var(--accent)',
                           background: 'none', border: 'none', padding: 0, cursor: 'pointer' }}>
                  <Pencil size={12} /> Ändern
                </button>
              </div>
            ))}

            {opError && <ErrorText msg={opError} />}
          </Card>

          <TileStack>
          {!own && people}
          {/* ── 2. Kontakt ───────────────────────────────────────────────────── */}
          {own && <Card title="Kontakt" icon={Phone}>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-start">
              {/* Die Kontakt-E-Mail IST das Postfach: gesetzt durch «Verbinden», geleert durch «Trennen». */}
              <ReadField label="E-Mail" value={base.email || (
                <span style={{ color: 'var(--fg-4)' }}>Postfach unter «Kommunikation» verbinden</span>)} />
              {own && (
                <Field name="phone" label="Telefon" value={form.phone} onChange={str('phone')} type="tel"
                  placeholder="+41 44 000 00 00" required onEnter={saveNow} />
              )}
            </div>
            {/* Beides liest die Website: für Besucher und für Google und Bing (`domain/opening`). */}
            <Field name="opening_hours" label="Öffnungszeiten" value={form.opening_hours} onChange={str('opening_hours')}
              placeholder="Mo–Fr 07:30–17:00" onEnter={saveNow}
              info="So stehen sie auf der Website. Mehrere Zeiten mit Komma: «Mo–Do 07:30–12:00, 13:00–17:00, Fr 07:30–12:00»." />
            <Field name="maps_url" label="Google-Maps-Profil" value={form.maps_url} onChange={str('maps_url')} type="url"
              placeholder="https://maps.app.goo.gl/…" onEnter={saveNow}
              info="In Google Maps das Profil öffnen, «Teilen», «Link kopieren». Daran erkennen Google und Bing, dass Website und Profil dieselbe Firma sind – mit der nächsten Auslieferung der Website." />
            {/* Website: abgeleitet aus dem Deployment, nicht editierbar. */}
            {own && <ReadField label="Website" link={base.website ?? undefined} value={base.website ? undefined : NOTHING} />}
          </Card>}

          {/* ── 4. Bankverbindung ────────────────────────────────────────────── */}
          {/* EINE Zahl: die IBAN (liest auch die QR-Rechnung, `services/qrbill`). */}
          {own && <Card title="Bankverbindung" icon={CreditCard}>
            <BankCard name={form.company_name} iban={form.iban} />
            <IbanField value={form.iban} onChange={str('iban')} required onEnter={saveNow} />
          </Card>}

          </TileStack>
          </TileRow>

          {/* ── 5. Gebiete (Weltkarte) und Rechtstexte ───────────────────────── */}
          {/* Die Karte ist global und hebt diese Gesellschaft hervor; lesen und zuweisen darf sie nur der Admin. */}
          {own && (isAdmin ? (
            <TileRow cols="7-5">
              <Card title="Gebiete" icon={MapIcon} wide><TerritoryMap highlight={record.object_id} embedded /></Card>
              {legal}
            </TileRow>
          ) : legal)}
          {own && people}
        </fieldset>
        {/* ►►► **Zeiterfassung der Gesellschaft** – nur für eine eigene und nur für den Admin
            (Feiertage, Nachweise, Regeln). */}
        {own && isAdmin && record.object_id != null && (
          <CompanyTime company={record.object_id} todo={sectionItems(todo, 'feiertage')} />
        )}
        {/* ►►► **Lohn** – Lohnlauf je Monat, Jahresende, Lohnzahlungen, Sätze je Stichtag; nur für eine eigene
            und nur der Admin. */}
        {own && isAdmin && record.object_id != null && <>
          <PayRun company={record.object_id} todo={sectionItems(todo, 'lohn').filter((i) => !i.key.startsWith('pay-year:'))} />
          <PayYearEnd company={record.object_id} todo={sectionItems(todo, 'lohn').filter((i) => i.key.startsWith('pay-year:'))} />
          <PayRates company={record.object_id} todo={sectionItems(todo, 'lohn-saetze')} />
        </>}
        {/* ►►► **Geld** – offene Posten, Bank, Bankdatei; nur für eine eigene. */}
        {own && record.object_id != null && <CompanyBooks company={record.object_id} name={organizationName(record) ?? `Gesellschaft ${record.object_id}`} isAdmin={isAdmin} operator={isOperator} />}
        {/* ►►► **MWST** (Buchhaltung 1a) – das Quartal wie auf dem Formular; nur der Admin. */}
        {own && isAdmin && record.object_id != null && <CompanyVat company={record.object_id} />}
        {/* ►►► **Bilanz und Gewinn** (Buchhaltung 3) – was die Firma hat, schuldet, verdient; abschliessen und festschreiben; nur der Admin. */}
        {own && isAdmin && record.object_id != null && <CompanyLedger company={record.object_id} />}
        {/* ►►► **Nachweise und Betrieb** – Fähigkeiten mit Nachweis, wer die Konformitätserklärung unterschreibt, Garantiefälle; für den Admin
            Stunden und Anlagen. */}
        {own && record.object_id != null && <CompanyFinish company={record.object_id} isAdmin={isAdmin} />}
        {/* ►►► **Konten bei Anbietern** (U117) – am Anbieter gepflegt, an der eigenen Gesellschaft alle in einer Liste; nur der Admin. */}
        {isAdmin && record.object_id != null && (own ? <AllLogins /> : <CompanyLogins company={record.object_id} />)}
        {record.object_id != null && <Deadlines objectId={record.object_id} />}
        <DocumentTiles objectId={record.object_id} />
        {/* Die Statistik der Website steht am Betreiber – er betreibt sie; sie fragt erst,
            wenn man zu ihr hinunterscrollt. */}
        {isOperator && <>
          <SectionSep label="Website" icon={Globe} jump />
          <CompanyShop />
          <WhenSeen><SiteStats /></WhenSeen>
        </>}
        </DetailBody>
      </RecordPane>
    </div>
  );
}


/** Der Verlauf einer Firma – der ihrer Personen, nur lesend.
 *  An einer eigenen Gesellschaft darüber, getrennt: was die KI als Spam aussortiert hat. */
function CompanyHistory({ company, name, own }: { company: number; name: string; own: boolean }) {
  return (
    <>
      {own && <HeldInquiries company={company} />}
      <HistoryCard objectId={company}>
        {(kind) => <Communication company={company} companyName={name} ownCompany={own} kind={kind} />}
      </HistoryCard>
      {own && <RestMails of={{ company }} />}
    </>
  );
}

/** Die IBAN als Karte – dieselbe Zahl wie im Feld darunter, in Vierergruppen. */
function BankCard({ name, iban }: { name: string; iban: string }) {
  if (!iban.trim()) return null;
  return (
    <div className="erp-card" aria-hidden>
      <svg viewBox="0 0 400 168" preserveAspectRatio="xMaxYMin slice"><path d="M262 -8 326 62H420" /></svg>
      <span style={{ fontSize: 14, fontWeight: 600 }}>{name}</span>
      <b className="ix-tnum"><IdentText text={iban} /></b>
    </div>
  );
}
