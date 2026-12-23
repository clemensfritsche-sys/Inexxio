'use client';

import { useState, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Mail } from 'lucide-react';
import { ClaudeList, PasskeyList } from '@/components/erp/person-access';
import { Communication } from '@/components/erp/communication';
import { nn, userDisplayName } from '@/lib/utils';
import { NOTHING, day, today, when } from '@/lib/when';
import { ROLE_CFG, isStaff, userStatus } from '@/lib/record-status';
import { ROLES, lookup } from '@/lib/vocab';
import { api } from '@/lib/api';
import { Deadlines } from '@/components/erp/deadlines';
import { Card, RecordPane, DetailBody, DetailHeader, ReadField, TodoAt, TodoChip } from '@/components/erp/detail-frame';
import { DocumentTiles } from '@/components/erp/documents';
import { TimeCard } from '@/components/erp/time/time-card';
import { PayCard, useFormerPay } from '@/components/erp/pay/pay-card';
import { sectionItems, todoChanged } from '@/lib/todo';
// **ERP ist Master, das Profil ist der Spiegel** – der Profil-Teil nutzt dieselben Bausteine
// wie das Konto (ein Formular, ein Auto-Save, Google-Adress-Suche); dazu nur die ERP-Extras
// (Rolle, Anstellung, System).
import { DayField, Field, SelectField } from '@/components/form/field';
import { ChangesSwitch } from '@/components/erp/history';
import { AddressBook } from '@/components/erp/address-book';
import { Competences } from '@/components/erp/competences';
import { CompanyField } from '@/components/erp/company-field';
import { useMapsApiKey } from '@/lib/use-maps-key';
import { useAutosaveValue } from '@/lib/use-autosave';
import { SaveStatusIndicator } from '@/components/form/save-status';
import type { ErpAdminUpdate, NewsletterState, Todo, UserProfile, UserRole } from '@/types';
import { qk } from '@/lib/queries';
import { errorText, useAction } from '@/lib/use-action';
import { SEP } from '@/lib/words';

// ►►► **Eine Seite aus Abschnitten – dieselben wie im Konto** (`Card` = `.kt-sec`, Felder `form/field`). ◄◄◄
// Keine Reiter, keine Karten: Verlauf · Zeit · Zahlungen · Person · Adressen · Firma · Mitarbeit ·
// Newsletter · Sicherheit · System, getrennt von Haarlinien. Was die Person im Konto sieht, sieht
// das Personal hier genauso – dazu nur die ERP-Extras (Mitarbeit, System).

/**
 * ►► **Die E-Mail** ◄◄ – sie ist die Anmeldung, darum speichert sie nie von selbst: gezeigt, und ändern lässt sie der
 * Server nur den Admin und nur, solange sich die Person noch nie angemeldet hat (`may_email`; danach sie selbst im Konto).
 */
function EmailField({ record }: { record: UserProfile }) {
  const [value, setValue] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht geändert.');
  if (!record.may_email || value == null) {
    return <ReadField label="E-Mail" value={<>{record.email}
      {record.may_email && <button type="button" className="erp-linkbtn" style={{ marginLeft: 8 }}
        data-tip="Möglich, solange sich diese Person noch nie angemeldet hat" onClick={() => setValue(record.email)}>
        Ändern</button>}</>} />;
  }
  const save = async () => {
    if (await run(async () => { await api.changeContactEmail(record.object_id as number, value.trim()); return true; })) setValue(null);
  };
  return (
    <Field name="email" label="E-Mail" type="email" value={value} onChange={setValue} error={error || null} required autoFocus
      onEnter={() => void save()} aside={(
        <span style={{ display: 'inline-flex', gap: 12 }}>
          <button type="button" className="erp-linkbtn" disabled={busy || !value.trim() || value.trim() === record.email}
            onClick={() => void save()}>Speichern</button>
          <button type="button" className="erp-linkbtn" onClick={() => setValue(null)}>Abbrechen</button>
        </span>)} />
  );
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

export function userInitials(name: string, email: string): string {
  if (name && name !== email) {
    return name.split(' ').filter(Boolean).map(n => n[0]).join('').toUpperCase().slice(0, 2);
  }
  return email[0]?.toUpperCase() ?? '?';
}

// ─── Formular (Spiegel des Profils + ERP-Extras) ───────────────────────────────

/** Die Sprache, in der wir der Person schreiben – automatische Mails folgen ihr. */
export type Language = NonNullable<ErpAdminUpdate['language']>;
export const LANGUAGES: Record<Language, string> = { de: 'Deutsch', fr: 'Französisch', en: 'Englisch', it: 'Italienisch' };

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
function NewsletterConsent({ person }: { person: number }) {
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
      ) : (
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
 * Die Stammdaten in Abschnitten: Person · Adressen · Firma · Mitarbeit · Newsletter · Sicherheit ·
 * System. **Ein Formular, ein Auto-Save** für Person und Rolle (der Stand steht unter «Person»);
 * Adressen, Firma, Kompetenzen und Newsletter speichern selbst.
 */
function ProfileForm({ record, isAdmin, own, todo, children }: {
  record: UserProfile; isAdmin: boolean; todo?: Todo | null;
  /** Der eigene Datensatz: wer ihn hier nicht ändern darf, tut es im Konto. */
  own: boolean;
  /** Was zwischen «Firma» und «Mitarbeit» steht: der Lohn. */
  children?: ReactNode;
}) {
  // Ändern darf, wem der Server es sagt (`may_edit`, `domain/policy`): Kunden jedes Personal,
  // Mitarbeitende nur der Admin. Die Rolle vergibt nur der Admin.
  const canEdit = record.may_edit;
  const ro = !canEdit;
  const viaAccount = own && ro;
  const mapsKey = useMapsApiKey();
  // **Einmal befüllt** – ein neuer `record` nach dem Auto-Save überschreibt nichts, was gerade
  // getippt wird. Ein anderer Datensatz ist ein neues Formular (`key` am Aufrufer).
  const [form, setForm] = useState<ERPForm>(() => buildForm(record));
  const objectId = record.object_id;
  const { status, errorMsg, saveNow } = useAutosaveValue(
    form,
    async (v) => {
      if (!canEdit || !objectId) return;
      // Die Liste lädt `lib/use-feed` nach (`DATA_CHANGED`) – der neue `record` kommt von dort.
      await api.updateErpRecord(objectId, mapUpdate(v));
      todoChanged();
    },
  );

  function set<K extends keyof ERPForm>(key: K, value: ERPForm[K]) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }
  const str = (k: StrKey) => (canEdit ? (val: string) => setForm((prev) => ({ ...prev, [k]: val })) : undefined);
  // **Pflicht sagt der Server** (`people.required_fields`) – hier nur die Markierung «· fehlt».
  const needed = (k: StrKey) => (record.required_fields ?? []).includes(k);
  const staff = isStaff(record.role);

  return (
    <>
      <Card title="Person" anchor="person" jump extra={<TodoChip items={sectionItems(todo, 'person')} take={!viaAccount} />}
        right={canEdit ? <SaveStatusIndicator status={status} errorMsg={errorMsg} />
          : viaAccount ? <AccountLink anchor="person" /> : undefined}>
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

      {/* Dieselbe Maske wie im Konto. */}
      <Card title="Adressen" anchor="adressen" jump extra={<TodoChip items={sectionItems(todo, 'adressen')} take={!viaAccount} />}
        right={viaAccount ? <AccountLink anchor="adressen" /> : undefined}>
        <AddressBook owner={record.object_id ?? null} account="private"
          addresses={record.addresses ?? []} loginEmail={record.email} readOnly={ro}
          mapsKey={mapsKey} />
      </Card>

      {/* ►►► **Das Personal ordnet zu – aus den bestehenden Firmen.** ◄◄◄ Neu angelegt wird
          über «+» im Feed. Eine fremde Firma ist nur ihre Identität; für Personal muss es eine
          unserer Gesellschaften sein (`people.assert_employment`). */}
      <Card title="Firma" jump>
        <CompanyField company={record.company} readOnly={ro} search
          country={record.addresses?.[0]?.country}
          onLink={(id) => api.updateErpRecord(record.object_id as number,
            { company_object_id: id }).then(() => undefined)} />
        {record.company && (
          <AddressBook owner={record.object_id ?? null} account="business"
            addresses={record.addresses ?? []} loginEmail={record.email} readOnly={ro}
            mapsKey={mapsKey} />
        )}
      </Card>

      {children}

      {/* ►►► **Die Rolle ist der ZUGANG** (`people.STAFF_ROLES`) – nur im ERP. ◄◄◄ Lieferant ↔ Kunde
          ist eine Eigenschaft des Vorgangs, nicht der Person. */}
      <Card title={staff ? 'Mitarbeit' : 'Rolle'}>
        {canEdit && isAdmin ? (
          <SelectField name="role" label="Rolle" value={form.role} onChange={(x) => set('role', x as UserRole)}
            options={ROLES.map((r) => ({ value: r, label: ROLE_CFG[r].label }))} />
        ) : (
          <ReadField label="Rolle" value={lookup(ROLE_CFG, form.role)?.label ?? form.role} />
        )}
        {staff && <Competences record={record} />}
      </Card>

      <Card title="Newsletter">
        {record.object_id != null && <NewsletterConsent person={record.object_id} />}
      </Card>

      {/* ►►► **Sicherheit – dasselbe Bauteil wie im Konto** (ERP ist Master): Passkeys und
          Verbindungen mit Claude. Nur die Person selbst und der Admin (`may_access`, «person.access»). */}
      {record.may_access && record.object_id != null && (
        <Card title="Sicherheit" anchor="zugang"
          info="Wie die Person hereinkommt: ihre Passkeys und ihre Verbindungen mit Claude. Entfernen und Trennen gelten sofort.">
          <PasskeyList owner={record.object_id} />
          {staff && <ClaudeList owner={record.object_id} />}
        </Card>
      )}

      <Card title="System">
        <div className="kt-grid2">
          <ReadField label="Anmeldung" value={signInLabel(record.last_sign_in_provider)} />
          {/* Die Passkeys selbst stehen in «Sicherheit» – wer sie nicht sieht, sieht hier ihre Zahl. */}
          {!record.may_access && (
            <ReadField label="Passkeys" value={passkeyLabel(record.passkey_count)} />
          )}
          <ReadField label="Letzte Anmeldung" value={when(record.last_login_at)} />
          <ReadField label="Erstellt" value={when(record.created_at)} />
          <ReadField label="Zuletzt geändert" value={when(record.updated_at)} />
        </div>
        {isAdmin && (
          <ReadField label="Firebase UID" value={record.firebase_uid} />
        )}
      </Card>
    </>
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

export function UserDetail({ record, isAdmin, onBack, me, todo }: {
  record: UserProfile;
  isAdmin: boolean;
  onBack: () => void;
  /** Wer gerade arbeitet – Absender einer neuen Nachricht. */
  me?: { object_id: number; name: string } | null;
  /** Was zu tun ist – die Zahl am Symbol (wie im Feed), dazu je Abschnitt. */
  todo?: Todo | null;
}) {
  const rc       = userStatus(record);
  const name     = userDisplayName(record);
  const hasName  = !!name && name !== record.email;
  const initials = userInitials(name, record.email);
  // «Änderungen zeigen» im Verlauf – standardmässig aus.
  const [changes, setChanges] = useState(false);
  const id = record.object_id;
  const formerPay = useFormerPay(id, isAdmin && !isStaff(record.role));

  // Eine Person wird nicht deaktiviert – sie wechselt die Rolle (Abschnitt «Mitarbeit»).

  return (
    <div className="flex flex-col h-full">
      {/* Kopf – die EINE Anatomie aller Datensatz-Fenster (`DetailHeader`). */}
      <DetailHeader
        type="user" title={hasName ? name : null} placeholder="Kein Name"
        objectId={id} onBack={onBack}
        status={rc}
        photoUrl={record.photo_url} initials={initials} todo={todo}
      />

      <RecordPane>
        <DetailBody>
          {id != null && (
            <Card title="Verlauf" jump right={<ChangesSwitch on={changes} onChange={setChanges} />}>
              <TodoAt part="kommunikation" objectId={id}>
                <Communication me={me} changes={changes}
                  person={{ object_id: id, name: hasName ? name : record.email }} />
              </TodoAt>
            </Card>
          )}
          {/* ►►► **Zeit** – eigener Datensatz oder Admin, und nur für Personal. Der Server prüft es
              noch einmal (`time_book.may_see`). */}
          {id != null && isStaff(record.role) && (isAdmin || me?.object_id === id) && (
            <TimeCard person={id} todo={sectionItems(todo, 'zeiterfassung')} />
          )}
          <ProfileForm key={id} record={record} isAdmin={isAdmin} own={id != null && me?.object_id === id} todo={todo}>
            {/* ►►► **Lohn** – dieselbe Sicht wie «Zeit», nach dem, wer die Person ist (gemeldet wird er einmal); nach
                dem Austritt für den Admin weiter, solange Lohnpapiere da sind. */}
            {id != null && ((isStaff(record.role) && (isAdmin || me?.object_id === id)) || formerPay) && (
              <PayCard person={id} me={me?.object_id} todo={sectionItems(todo, 'lohn')} />
            )}
          </ProfileForm>
          {id != null && <Deadlines objectId={id} start={{ party: String(id) }} />}
          <DocumentTiles objectId={id} />
        </DetailBody>
      </RecordPane>
    </div>
  );
}
