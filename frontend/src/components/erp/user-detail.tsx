'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BriefcaseBusiness, Building2, Fingerprint, Mail, MapPin, MonitorCog, UserRound } from 'lucide-react';
import { ClaudeList, PasskeyList, SignOutEverywhere } from '@/components/erp/person-access';
import { Communication } from '@/components/erp/communication';
import { RestMails } from '@/components/erp/communication/rest';
import { nn, personFullName, userDisplayName } from '@/lib/utils';
import { NOTHING, day, today, when } from '@/lib/when';
import { ROLE_CFG, isStaff, userStatus } from '@/lib/record-status';
import { ROLES, lookup } from '@/lib/vocab';
import { LANGUAGES, type Language } from '@/lib/languages';
import { api } from '@/lib/api';
import { PartyOrders } from '@/components/erp/party-orders';
import { Deadlines } from '@/components/erp/deadlines';
import { CallLink, Card, RecordPane, DetailBody, DetailHeader, ReadField, TileRow, TileStack, TodoChip } from '@/components/erp/detail-frame';
import { DocumentTiles } from '@/components/erp/documents';
import { TimeMonth, TimeToday } from '@/components/erp/time/time-card';
import { TodoTiles } from '@/components/erp/overview-ui';
import { PersonOverview, userInitials } from '@/components/erp/user-overview';
import { PayCard, useFormerPay } from '@/components/erp/pay/pay-card';
import { sectionItems } from '@/lib/todo';
// **ERP ist Master, das Profil ist der Spiegel** – der Profil-Teil nutzt dieselben Bausteine
// wie das Konto (ein Formular, ein Auto-Save, Google-Adress-Suche); dazu nur die ERP-Extras
// (Rolle, Anstellung, System).
import { DayField, Field, SelectField } from '@/components/form/field';
import { HistoryCard } from '@/components/erp/history';
import { Pinned } from '@/components/erp/pinned';
import { AddressBook } from '@/components/erp/address-book';
import { Competences } from '@/components/erp/competences';
import { CompanyField } from '@/components/erp/company-field';
import { useMapsApiKey } from '@/lib/use-maps-key';
import { changesSince } from '@/lib/open-saves';
import { useAutosaveValue } from '@/lib/use-autosave';
import { SaveStatusIndicator } from '@/components/form/save-status';
import type { ErpAdminUpdate, NewsletterState, Todo, UserProfile, UserRole } from '@/types';
import { qk } from '@/lib/queries';
import { errorText, useAction } from '@/lib/use-action';
import { SEP } from '@/lib/words';

// ►►► **Die Kachelseite einer Person** (Design-System §7, wie das Unternehmen). ◄◄◄ Zuoberst der Überblick, daneben beim
// Personal die Zeit von heute (der Wischknopf ist am Handy gleich da), bei allen anderen die Person; dann «Zu tun»,
// Verlauf, Kalender, Stammdaten, Lohn, Zugang, Fristen, Dokumente. Was die Person im Konto sieht, sieht das Personal
// hier mit denselben Bausteinen – dazu nur die ERP-Extras (Mitarbeit, System).

/**
 * ►► **Die E-Mail** ◄◄ – sie ist die Anmeldung, darum speichert sie nie von selbst. Solange sich die Person noch nie
 * angemeldet hat, trägt das Büro die erste ein; eine vorhandene ändert oder leert nur der Admin (`may_email`). Danach
 * ändert sie die Person selbst im Konto.
 */
function EmailField({ record }: { record: UserProfile }) {
  const [value, setValue] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht geändert.');
  if (!record.may_email || value == null) {
    return <ReadField label="E-Mail" value={<>{record.email ?? 'Keine'}
      {record.may_email && <button type="button" className="erp-linkbtn" style={{ marginLeft: 8 }}
        data-tip="Möglich, solange sich diese Person noch nie angemeldet hat" onClick={() => setValue(record.email ?? '')}>
        {record.email ? 'Ändern' : 'Eintragen'}</button>}</>} />;
  }
  const next = value.trim();
  // Leeren hängt eine Adresse von einer doppelten Person ab – nie bei Personal.
  const clears = !next && !!record.email && !isStaff(record.role);
  const save = async () => {
    if (await run(async () => { await api.changeContactEmail(record.object_id as number, next); return true; })) setValue(null);
  };
  return (
    <Field name="email" label="E-Mail" type="email" value={value} onChange={setValue} error={error || null} autoFocus
      onEnter={() => void save()} aside={(
        <span style={{ display: 'inline-flex', gap: 12 }}>
          <button type="button" className="erp-linkbtn" disabled={busy || (!next && !clears) || next === record.email}
            onClick={() => void save()}>{clears ? 'E-Mail entfernen' : 'Speichern'}</button>
          <button type="button" className="erp-linkbtn" onClick={() => setValue(null)}>Abbrechen</button>
        </span>)} />
  );
}

// ─── Formular (Spiegel des Profils + ERP-Extras) ───────────────────────────────

/** Die Sprache, in der wir der Person schreiben – automatische Mails folgen ihr. */

interface ERPForm {
  role: UserRole;
  language: Language;
  first_name: string;
  last_name: string;
  date_of_birth: string;
  phone: string;
}

type StrKey = { [K in keyof ERPForm]: ERPForm[K] extends string ? K : never }[keyof ERPForm];

function buildForm(p: UserProfile): ERPForm {
  return {
    role: p.role,
    language: (p.language in LANGUAGES ? p.language : 'de') as Language,
    first_name: p.first_name ?? '',
    last_name: p.last_name ?? '',
    date_of_birth: p.date_of_birth ?? '',
    phone: p.phone ?? '',
  };
}

/**
 * Form → Update-Payload. Eintritt, Pensum und Austritt stehen im Vertrag der Zeiterfassung
 * (`time/time-contracts`); Firma (`CompanyField`) und Anschriften (`AddressBook`) speichern selbst.
 */
function mapUpdate(v: ERPForm): ErpAdminUpdate {
  return {
    role: v.role,
    language: v.language,
    first_name: nn(v.first_name),
    last_name: nn(v.last_name),
    date_of_birth: nn(v.date_of_birth),
    phone: nn(v.phone),
  };
}

/**
 * ►►► **Der Newsletter einer Person – Zustand, Nachweis, eine Handlung.** ◄◄◄ Anmelden kann das ERP
 * niemanden: es schickt die Bitte um Bestätigung. Abmelden geht. Darunter der Nachweis mit Datum und
 * Quelle, der Wortlaut im Hover.
 */
function NewsletterConsent({ person, email }: { person: number; email: string | null }) {
  const qc = useQueryClient();
  const state = useQuery({
    queryKey: qk.newsletter(person),
    queryFn: ({ signal }) => api.personNewsletter(person, { signal }),
    meta: { what: 'Newsletter-Stand' },
  }).data ?? null;
  const [note, setNote] = useState<string | null>(null);
  const { busy, run } = useAction();
  // Die Antwort IST der neue Stand; die Bitte steht danach im Verlauf (`lib/feed.TOUCHES`).
  const act = async (call: () => Promise<NewsletterState>, done: string) => {
    setNote(null);
    const s = await run(call, (e) => setNote(errorText(e, 'Hat nicht geklappt.')));
    if (s) { qc.setQueryData(qk.newsletter(person), s); setNote(done); }
  };
  if (!state) return null;
  const on = state.subscribed;
  return (
    <>
      <div className="kt-card">
        <span className="kt-card-ic"><Mail aria-hidden /></span>
        <div style={{ flex: 1, minWidth: 0 }}>
          <span className="kt-card-tag">«Post von INEXXIO»</span>
          <div className="kt-card-text">
            {on ? 'Angemeldet' : 'Nicht angemeldet'}
            {state.since && <small>{on ? 'Seit' : 'Abgemeldet am'} {day(state.since)}{SEP}{state.source}</small>}
          </div>
        </div>
      </div>
      {on ? (
        <button type="button" className="kt-add" disabled={busy}
          data-tip="Im Namen der Person abmelden – z. B. wenn sie es am Telefon sagt"
          onClick={() => act(() => api.unsubscribeNewsletter(person), 'Abgemeldet.')}>Abmelden</button>
      ) : !email ? <p className="kt-note">Ohne E-Mail kein Newsletter.</p> : (
        <button type="button" className="kt-add" disabled={busy}
          data-tip="Schickt die Bitte um Bestätigung – angemeldet ist sie erst mit ihrem Klick"
          onClick={() => act(() => api.inviteNewsletter(person), 'Einladung verschickt – sie steht im Verlauf.')}>
          Einladung senden</button>
      )}
      {note && <p className="kt-note">{note}</p>}
      {state.history.length > 0 && (
        <div style={{ display: 'grid', gap: 2, fontSize: 13, color: 'var(--fg-3)' }}>
          {state.history.map((r, i) => (
            <span key={i} className="tabular-nums" data-tip={r.wording ?? undefined}>
              {day(r.at)}{SEP}{r.subscribed ? 'Angemeldet' : 'Abgemeldet'}{SEP}{r.source}
            </span>
          ))}
        </div>
      )}
    </>
  );
}

/** **«Ergänzen im Konto»** – die eigenen Angaben pflegt die Person dort; hier darf es nur der Admin. */
function AccountLink({ anchor }: { anchor: 'person' | 'adressen' }) {
  return <a href={`/konto#${anchor}`} className="erp-linkbtn">Ergänzen im Konto</a>;
}

/**
 * **Ein Formular, ein Auto-Save** für Person und Rolle (der Stand steht unter «Person»); Adressen, Firma, Fähigkeiten und
 * Newsletter speichern selbst.
 */
function usePersonForm(record: UserProfile) {
  // Ändern darf, wem der Server es sagt (`may_edit`, `domain/policy`): Kunden jedes Personal,
  // Mitarbeitende nur der Admin. Die Rolle vergibt nur der Admin.
  const canEdit = record.may_edit;
  // **Einmal befüllt** – ein neuer `record` nach dem Auto-Save überschreibt nichts, was gerade
  // getippt wird. Ein anderer Datensatz ist ein neues Formular (`key` am Aufrufer).
  const [form, setForm] = useState<ERPForm>(() => buildForm(record));
  const [save] = useState(() => changesSince(mapUpdate(buildForm(record))));
  const objectId = record.object_id;
  const { status, errorMsg, saveNow } = useAutosaveValue(
    form,
    async (v) => {
      if (!canEdit || !objectId) return;
      // Die Liste lädt `lib/use-feed` nach (`DATA_CHANGED`) – der neue `record` kommt von dort.
      await save(mapUpdate(v), (changed) => api.updateErpRecord(objectId, changed));
    },
  );
  const set = <K extends keyof ERPForm>(key: K, value: ERPForm[K]) => setForm((prev) => ({ ...prev, [key]: value }));
  return { form, set, saveNow, saved: <SaveStatusIndicator status={status} errorMsg={errorMsg} /> };
}
type PersonForm = ReturnType<typeof usePersonForm>;

/** Was eine Kachel der Stammdaten wissen muss. */
interface TileProps {
  record: UserProfile; todo?: Todo | null;
  /** Der eigene Datensatz, den man hier nicht ändern darf: man tut es im Konto. */
  viaAccount: boolean;
}

function PersonTile({ record, todo, viaAccount, f }: TileProps & { f: PersonForm }) {
  const { form, set, saveNow } = f;
  const ro = !record.may_edit;
  const str = (k: StrKey) => (ro ? undefined : (val: string) => set(k, val));
  // **Pflicht sagt der Server** (`people.required_fields`) – hier nur die Markierung «| fehlt».
  const needed = (k: StrKey) => (record.required_fields ?? []).includes(k);
  return (
    <Card title="Person" icon={UserRound} anchor="person" jump extra={<TodoChip items={sectionItems(todo, 'person')} take={!viaAccount} />}
      right={!ro ? f.saved : viaAccount ? <AccountLink anchor="person" /> : undefined}>
      <div className="kt-grid2">
        <Field name="first_name" label="Vorname" value={form.first_name} onChange={str('first_name')}
          readOnly={ro} placeholder="Max" onEnter={saveNow} required={needed('first_name')} />
        <Field name="last_name" label="Nachname" value={form.last_name} onChange={str('last_name')}
          readOnly={ro} placeholder="Muster" onEnter={saveNow} required={needed('last_name')} />
        <Field name="phone" label="Telefon" type="tel" value={form.phone} onChange={str('phone')}
          readOnly={ro} placeholder="+41 44 000 00 00" onEnter={saveNow} required={needed('phone')} />
        <DayField name="date_of_birth" label="Geburtsdatum" value={form.date_of_birth} readOnly={ro}
          onChange={(v) => set('date_of_birth', v)} onEnter={saveNow} required={needed('date_of_birth')} max={today()} />
        <EmailField key={record.email} record={record} />
        {/* Gesetzt, wenn die Person uns zum ersten Mal schreibt; automatische Mails folgen ihr. */}
        {ro ? (
          <ReadField label="Sprache" value={LANGUAGES[form.language]} />
        ) : (
          <SelectField name="language" label="Sprache" value={form.language}
            onChange={(x) => set('language', x as Language)}
            options={(Object.keys(LANGUAGES) as Language[]).map((l) => ({ value: l, label: LANGUAGES[l] }))} />
        )}
      </div>
    </Card>
  );
}

/** Die privaten Anschriften – dieselbe Maske wie im Konto. */
function AddressTile({ record, todo, viaAccount, mapsKey }: TileProps & { mapsKey: string | null | undefined }) {
  return (
    <Card title="Adressen" icon={MapPin} anchor="adressen" jump extra={<TodoChip items={sectionItems(todo, 'adressen')} take={!viaAccount} />}
      right={viaAccount ? <AccountLink anchor="adressen" /> : undefined}>
      <AddressBook owner={record.object_id ?? null} account="private"
        addresses={record.addresses ?? []} loginEmail={record.email ?? ''} readOnly={!record.may_edit}
        mapsKey={mapsKey} />
    </Card>
  );
}

/** ►►► **Das Personal ordnet zu – aus den bestehenden Firmen.** ◄◄◄ Neu angelegt wird über «+» im Feed. Eine fremde
 *  Firma ist nur ihre Identität; für Personal muss es eine unserer Gesellschaften sein (`people.assert_employment`). */
function CompanyTile({ record, mapsKey }: { record: UserProfile; mapsKey: string | null | undefined }) {
  const ro = !record.may_edit;
  return (
    <Card title="Firma" icon={Building2} jump>
      <CompanyField company={record.company} readOnly={ro} search
        country={record.addresses?.[0]?.country}
        onLink={(id) => api.updateErpRecord(record.object_id as number,
          { company_object_id: id }).then(() => undefined)} />
      {record.company && (
        <AddressBook owner={record.object_id ?? null} account="business"
          addresses={record.addresses ?? []} loginEmail={record.email ?? ''} readOnly={ro}
          mapsKey={mapsKey} />
      )}
    </Card>
  );
}

/** ►►► **Die Rolle ist der ZUGANG** (`people.STAFF_ROLES`) – nur im ERP. ◄◄◄ Lieferant ↔ Kunde ist eine Eigenschaft
 *  des Vorgangs, nicht der Person. */
function RoleTile({ record, isAdmin, f }: { record: UserProfile; isAdmin: boolean; f: PersonForm }) {
  const staff = isStaff(record.role);
  return (
    <Card title={staff ? 'Mitarbeit' : 'Rolle'} icon={BriefcaseBusiness}>
      {record.may_edit && isAdmin ? (
        <SelectField name="role" label="Rolle" value={f.form.role} onChange={(x) => f.set('role', x as UserRole)}
          options={ROLES.map((r) => ({ value: r, label: ROLE_CFG[r].label }))} />
      ) : (
        <ReadField label="Rolle" value={lookup(ROLE_CFG, f.form.role)?.label ?? f.form.role} />
      )}
      {staff && <Competences record={record} />}
    </Card>
  );
}

function NewsletterTile({ person, email }: { person: number; email: string | null }) {
  return <Card title="Newsletter" icon={Mail}><NewsletterConsent person={person} email={email} /></Card>;
}

/** ►►► **Sicherheit – dasselbe Bauteil wie im Konto** (ERP ist Master): Passkeys und Verbindungen mit Claude. Nur die
 *  Person selbst und der Admin (`may_access`, «person.access»). Daneben, was das System über sie weiss. */
function AccessTiles({ record, isAdmin }: { record: UserProfile; isAdmin: boolean }) {
  const access = record.may_access && record.object_id != null;
  return (
    <TileRow cols={access ? '6-6' : undefined}>
      {access && (
        <Card title="Sicherheit" icon={Fingerprint} anchor="zugang"
          info="Wie die Person hereinkommt: ihre Passkeys und ihre Verbindungen mit Claude. Entfernen und Trennen gelten sofort.">
          <PasskeyList owner={record.object_id as number} />
          {isStaff(record.role) && <ClaudeList owner={record.object_id as number} />}
          <SignOutEverywhere owner={record.object_id as number} staff={isStaff(record.role)} />
        </Card>
      )}
      <Card title="System" icon={MonitorCog}>
        <div className="kt-grid2">
          <ReadField label="Anmeldung" value={signInLabel(record.last_sign_in_provider)} />
          {/* Die Passkeys selbst stehen in «Sicherheit» – wer sie nicht sieht, sieht hier ihre Zahl. */}
          {!record.may_access && (
            <ReadField label="Passkeys" value={passkeyLabel(record.passkey_count)} />
          )}
          <ReadField label="Letzte Anmeldung" value={when(record.last_login_at)} />
          <ReadField label="Erstellt" value={when(record.created_at)} />
          <ReadField label="Zuletzt geändert" value={when(record.updated_at)} />
          {isAdmin && <ReadField label="Firebase UID" value={record.firebase_uid} />}
        </div>
      </Card>
    </TileRow>
  );
}

/** Anmeldeweg aus dem Firebase-ID-Token, in Klartext. */
function signInLabel(provider: string | null | undefined): string {
  const map: Record<string, string> = {
    'google.com': 'Google SSO',
    custom: 'Passkey',          // Passkey-Login stellt ein Firebase Custom Token aus
    emailLink: 'Anmeldelink',
    password: 'Passwort',
  };
  return provider ? (map[provider] ?? provider) : NOTHING;
}

function passkeyLabel(count: number | null | undefined): string {
  const n = count ?? 0;
  return n === 0 ? 'Keiner eingerichtet' : `${n} Gerät${n === 1 ? '' : 'e'}`;
}

/** Wer gerade arbeitet – Absender einer neuen Nachricht. */
type Me = { object_id: number; name: string } | null;

/** Alle Kacheln einer Person, von oben nach unten; am Handy dieselbe Reihenfolge in einer Spalte. */
function PersonTiles({ record, id, isAdmin, me, todo, title, initials }: {
  record: UserProfile; id: number; isAdmin: boolean; me?: Me; todo?: Todo | null; title: string; initials: string;
}) {
  const f = usePersonForm(record);
  const mapsKey = useMapsApiKey();
  const own = me?.object_id === id;
  const staff = isStaff(record.role);
  // ►►► **Zeit und Lohn** – eigener Datensatz oder Admin, und nur für Personal. Der Server prüft es noch einmal
  // (`time_book.may_see`). Nach dem Austritt sieht der Admin den Lohn weiter, solange Lohnpapiere da sind.
  const seesTime = staff && (isAdmin || own);
  const formerPay = useFormerPay(id, isAdmin && !staff);
  const tile = { record, todo, viaAccount: own && !record.may_edit };
  const person = <PersonTile {...tile} f={f} />;
  const address = <AddressTile {...tile} mapsKey={mapsKey} />;
  const role = <RoleTile record={record} isAdmin={isAdmin} f={f} />;
  const news = <NewsletterTile person={id} email={record.email} />;
  // Gleich hohe Spalten: eine Firma bringt ihr Adressbuch mit – dann steht der höhere Newsletter links, sonst die Rolle. Bestimmt einmal beim Öffnen, damit nichts springt.
  const [firm] = useState(!!record.company);
  return (
    <>
      <TileRow cols="5-7">
        <PersonOverview record={record} initials={initials} seesTime={seesTime} todo={todo} />
        {seesTime ? <TimeToday person={id} /> : person}
      </TileRow>
      <TodoTiles items={todo?.items ?? []} />
      <HistoryCard objectId={id}>{(kind) => (
        <Communication me={me} kind={kind} person={{ object_id: id, name: title, email: record.email }} />
      )}</HistoryCard>
      {own && staff && <RestMails of={{ person: id }} />}
      {/* Auch Personal kann bestellen – ohne Auftrag fragt die Kachel dort nicht danach. */}
      <PartyOrders objectId={id} party={id} onlyWithOrders={staff} />
      {seesTime ? (
        <>
          <TimeMonth person={id} todo={sectionItems(todo, 'zeiterfassung')} />
          <TileRow cols="6-6">{person}{address}</TileRow>
          <TileRow cols="6-6">
            <CompanyTile record={record} mapsKey={mapsKey} />
            <TileStack>{role}{news}</TileStack>
          </TileRow>
        </>
      ) : (
        <TileRow cols="6-6">
          <TileStack>{address}{firm ? news : role}</TileStack>
          <TileStack><CompanyTile record={record} mapsKey={mapsKey} />{firm ? role : news}</TileStack>
        </TileRow>
      )}
      {(seesTime || formerPay) && <PayCard person={id} me={me?.object_id} todo={sectionItems(todo, 'lohn')} />}
      <AccessTiles record={record} isAdmin={isAdmin} />
      <Deadlines objectId={id} start={{ party: String(id) }} />
      <DocumentTiles objectId={id} />
    </>
  );
}

export function UserDetail({ record, isAdmin, me, todo }: {
  record: UserProfile;
  isAdmin: boolean;
  me?: Me;
  /** Was zu tun ist – die Zahl am Symbol (wie im Feed), dazu je Abschnitt. */
  todo?: Todo | null;
}) {
  const name     = userDisplayName(record);
  const named    = personFullName(record);
  const initials = userInitials(named, record.email);
  const id = record.object_id;
  // Eine Person wird nicht deaktiviert – sie wechselt die Rolle («Mitarbeit»).
  return (
    <div className="flex flex-col h-full">
      {/* Kopf – die EINE Anatomie aller Datensatz-Fenster (`DetailHeader`). */}
      <DetailHeader
        type="user" title={named || null} placeholder="Kein Name"
        objectId={id}
        status={userStatus(record)} actions={id !== me?.object_id && <CallLink phone={record.phone} />}
        photoUrl={record.photo_url} initials={initials} todo={todo}
      />
      <RecordPane tiles>
        <DetailBody tiles>
          {record.object_id != null && <Pinned objectId={record.object_id} />}
          {id != null && <PersonTiles key={id} record={record} id={id} isAdmin={isAdmin} me={me} todo={todo}
            title={name} initials={initials} />}
        </DetailBody>
      </RecordPane>
    </div>
  );
}
