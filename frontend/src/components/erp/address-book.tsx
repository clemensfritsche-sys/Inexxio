'use client';

import { useEffect, useRef, useState } from 'react';
import { MapPin, Pencil, Plus, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { Field } from '@/components/form/field';
import { AddressField, type Address } from '@/components/erp/address-field';
import { ErrorText } from '@/components/erp/hints';
import { useAutosaveValue } from '@/lib/use-autosave';
import { createNewEntry } from '@/lib/new-entry';
import { onLeaving } from '@/lib/leaving';
import { tell } from '@/lib/notice';
import { SaveStatusIndicator } from '@/components/form/save-status';
import type { AddressEntry, AddressInput, UserProfile } from '@/types';
import { errorText } from '@/lib/use-action';
import { useT, type T } from '@/lib/lang';
import { ADDRESS_COUNTRIES, type AddressCountry } from '@/lib/vocab';
import { SEP } from '@/lib/words';

/**
 * **Die Anschriften EINES Kontos – dasselbe Bauteil für Privat und Geschäftskonto, für
 * Konto und ERP.**
 *
 * Je Konto eine **Liste**: die Rechnungsadresse zuoberst, darunter die Lieferadressen
 * (die erste ist der Standard; ohne eigene wird an die Rechnungsadresse geliefert). Der einzige Unterschied zwischen den Konten: im **Geschäftskonto** steht
 * an der Adresse eine **Rechnungs-E-Mail** – privat geht die Rechnung an die E-Mail der
 * Person.
 *
 * Wird die Standard-Lieferadresse entfernt, geht der Titel an die Rechnungsadresse zurück
 * (`address_book.remove`).
 *
 * Die Regeln stehen im Dienst (`services/address_book`); hier wird gezeichnet.
 */
/** Die Länder zur Wahl kommen aus `lib/vocab` (`domain/countries.ADDRESS_COUNTRIES`); hier steht
 *  nur ihr Name in der Sprache der Seite – getippt gegen die generierten Schlüssel. */
const countryNames = (t: T): Record<AddressCountry, string> => ({
  CH: t('Schweiz'), DE: t('Deutschland'), AT: t('Österreich'),
  FR: t('Frankreich'), IT: t('Italien'), LI: t('Liechtenstein'),
});
const countries = (t: T): [string, string][] => {
  const names = countryNames(t);
  return ADDRESS_COUNTRIES.map((c) => [c, names[c]]);
};

type Account = 'private' | 'business';

/**
 * **Der Platzhalter der Rechnungs-E-Mail** (#1042/#1043): sie ist freiwillig und fällt
 * leer auf die Login-/Kontakt-Adresse zurück – der Platzhalter nennt die **Regel**, nicht
 * nur die Adresse (sonst sähe er aus wie eine Vorbelegung).
 */
function inheritedEmail(t: T, login: string | null | undefined): string {
  return login ? t('übernimmt {mail}', { mail: login }) : t('rechnung@firma.ch');
}

export function AddressBook({ owner, account, addresses, loginEmail, readOnly, mapsKey, onSaved, draft, typing }: {
  /** `null` = die eigene Person (Konto), sonst ihre Objektnummer (ERP). */
  owner: number | null;
  account: Account;
  addresses: AddressEntry[];
  loginEmail: string;
  readOnly?: boolean;
  mapsKey: string | null | undefined;
  onSaved?: (u: UserProfile) => void;
  /** **Im Entwurf einer neuen Person** gibt es noch keinen Datensatz: dieselbe Maske, die
   *  Anschriften bleiben im Browser und gehen mit «Anlegen» an den Dienst (`PersonCreate.addresses`). */
  draft?: (update: (list: AddressEntry[]) => AddressEntry[]) => void;
  /** Im Entwurf: **was in der offenen Maske schon steht** (auch unvollständig; `null` = nichts) – so geht es mit
   *  «Anlegen» mit, ohne auf eine Pause zu warten, und was fehlt, wird genannt. */
  typing?: (key: Account, input: AddressInput | null) => void;
}) {
  const mine = addresses.filter((a) => a.account === account);
  const main = mine.find((a) => a.is_default_billing) ?? null;
  const delivery = mine.find((a) => a.is_default_delivery && a.id !== main?.id) ?? null;
  const rest = mine.filter((a) => a.id !== main?.id && a.id !== delivery?.id);
  const business = account === 'business';
  const [editing, setEditing] = useState<number | null>(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState('');
  const t = useT();
  const book = bookOf(owner, onSaved, draft, typing);
  const row = { book, account, loginEmail, readOnly, mapsKey };

  async function remove(id: number) {
    setError('');
    try {
      await book.remove(id);
    } catch (e) {
      setError(errorText(e, t('Nicht möglich.')));
    }
  }

  if (!main) {
    if (readOnly) return <p className="kt-note">{t('Keine Adresse erfasst')}</p>;
    const first = <NewAddress {...row} label={t('Rechnungsadresse')}
      extra={{ is_default_billing: true, is_default_delivery: true }} onDone={() => {}} />;
    return <FormCard>{first}</FormCard>;
  }

  // **Eine Liste, eine Zeile je Anschrift** – oben die Rechnungsadresse, darunter die
  // Lieferadressen. Ob es eine eigene Lieferadresse gibt, sagt die Liste selbst; wer an
  // die Rechnungsadresse liefert, sieht es am Wort.
  const lines: { a: AddressEntry; tag: string; note?: string; removable: boolean }[] = [
    { a: main, tag: delivery ? t('Rechnung') : t('Rechnung und Lieferung'), removable: false,
      note: t('Rechnung per E-Mail an {mail}', { mail: business ? main.email || loginEmail : loginEmail }) },
    ...(delivery ? [{ a: delivery, tag: t('Lieferung'), note: t('Standard'), removable: true }] : []),
    ...rest.map((a) => ({ a, tag: t('Lieferung'), removable: true })),
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {lines.map(({ a, tag, note, removable }) => (
        <div key={a.id} className="kt-card">
          <span className="kt-card-ic"><MapPin aria-hidden /></span>
          <div style={{ flex: 1, minWidth: 0 }}>
            {editing !== a.id && <span className="kt-card-tag">{tag}</span>}
            {editing === a.id ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <AddressRow entry={a} label={tag} email={business && a.id === main.id} {...row} />
                <button type="button" className="kt-pill kt-pill--ghost" style={{ alignSelf: 'flex-start' }}
                  onClick={() => setEditing(null)}>{t('Fertig')}</button>
              </div>
            ) : (
              <div className="kt-card-text">
                <div>{a.street1}</div>
                {a.street2 && <div>{a.street2}</div>}
                <div>{[a.zip, a.city].filter(Boolean).join(' ')}{SEP}{countries(t).find(([c]) => c === a.country)?.[1] ?? a.country}</div>
                {note && <small>{note}</small>}
              </div>
            )}
          </div>
          {!readOnly && editing !== a.id && (
            <div style={{ display: 'flex', gap: 6, flexShrink: 0 }}>
              <button type="button" className="kt-round" data-tip={t('Ändern')} aria-label={t('Ändern')}
                onClick={() => setEditing(a.id)}><Pencil size={16} /></button>
              {removable && (
                <button type="button" className="kt-round" data-tip={t('Entfernen')} aria-label={t('Entfernen')}
                  onClick={() => void remove(a.id)}><Trash2 size={16} /></button>
              )}
            </div>
          )}
        </div>
      ))}
      {!readOnly && (adding ? (
        <FormCard>
          <NewAddress {...row} label={t('Neue Lieferadresse')} extra={{ is_default_delivery: !delivery }}
            onDone={() => setAdding(false)} onCancel={() => setAdding(false)} />
        </FormCard>
      ) : (
        <button type="button" onClick={() => setAdding(true)} className="kt-add">
          <Plus size={16} /> {t('Lieferadresse hinzufügen')}
        </button>
      ))}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

function toAddress(a: AddressEntry): Address {
  return { street: a.street1, street2: a.street2 ?? '', zip: a.zip, city: a.city,
           region: a.region ?? '', country: a.country };
}

function toInput(a: Address): AddressInput {
  return { street1: a.street, street2: a.street2 || null, zip: a.zip, city: a.city,
           region: a.region || null, country: a.country || 'CH' };
}

type AddressGap = 'Strasse' | 'PLZ' | 'Ort';

/** Was einer Anschrift fehlt (Strasse, PLZ, Ort – wie `address_book._assert_complete`); einer ganz leeren fehlt nichts. */
export function addressGaps(a: AddressInput): AddressGap[] {
  const has = (v?: string | null) => !!v?.trim();
  if (![a.street1, a.street2, a.zip, a.city, a.region].some(has)) return [];
  return ([['Strasse', a.street1], ['PLZ', a.zip], ['Ort', a.city]] as const).filter(([, v]) => !has(v)).map(([k]) => k);
}

const complete = (a: Address) => !!(a.street.trim() && a.zip.trim() && a.city.trim());

/** **Noch nicht gespeichert – und warum**: erst, wenn die Karte verlassen ist (beim Tippen störte es). */
function Unsaved({ address }: { address: Address }) {
  const t = useT();
  const gaps = addressGaps(toInput(address));
  if (!gaps.length) return null;
  const words: Record<AddressGap, string> = { Strasse: t('Strasse und Hausnummer'), PLZ: t('PLZ'), Ort: t('Ort') };
  return <ErrorText msg={t('Noch nicht gespeichert – es fehlt: {was}', { was: gaps.map((g) => words[g]).join(', ') })} />;
}

/** Ist die Karte verlassen? Der Fokus ging auf ein Element ausserhalb – oder nirgends hin. */
function useLeft() {
  const [left, setLeft] = useState(false);
  return { left, watch: {
    onFocus: () => setLeft(false),
    onBlur: (e: React.FocusEvent) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setLeft(true); },
  } };
}

interface RowProps {
  book: Book; account: Account; loginEmail: string; readOnly?: boolean;
  mapsKey: string | null | undefined;
}

/** **Wohin eine Änderung geht** – an den Dienst (ein Datensatz) oder in den Entwurf (noch keiner). */
interface Book {
  /** Die Nummer der Anschrift, die daraus wurde. */
  add(input: AddressInput): Promise<number | null>;
  change(id: number, input: AddressInput): Promise<void>;
  remove(id: number): Promise<void>;
  /** Der Entwurf einer neuen Person: jede Taste gilt sofort, «Anlegen» wartet auf nichts. */
  typing?: (key: Account, input: AddressInput | null) => void;
}

let draftIds = 0;

function bookOf(owner: number | null, onSaved: ((u: UserProfile) => void) | undefined,
  draft: ((update: (list: AddressEntry[]) => AddressEntry[]) => void) | undefined,
  typing: ((key: Account, input: AddressInput | null) => void) | undefined): Book {
  if (draft) {
    return {
      typing,
      // Immer auf den neuesten Stand. Was eben noch getippt war, ist jetzt eine Zeile – beides in einem Zug,
      // sonst stünde die Anschrift zweimal im Entwurf.
      add: async (input) => {
        const id = --draftIds;
        const account = input.account === 'business' ? 'business' : 'private';
        typing?.(account, null);
        draft((now) => [...now, {
          id, account, street1: input.street1 ?? '',
          street2: input.street2 ?? null, zip: input.zip ?? '', city: input.city ?? '',
          region: input.region ?? null, country: input.country ?? 'CH', email: input.email ?? null,
          is_default_billing: !!input.is_default_billing, is_default_delivery: !!input.is_default_delivery,
        }]);
        return id;
      },
      change: async (id, input) => draft((now) => now.map((a) => (a.id === id ? {
        ...a, ...Object.fromEntries(Object.entries(input).filter(([, v]) => v !== undefined)),
      } : a))),
      remove: async (id) => draft((now) => now.filter((a) => a.id !== id)),
    };
  }
  const saved = (u: UserProfile) => onSaved?.(u);
  return {
    add: async (input) => {
      const u = await api.addAddress(owner, input);
      saved(u);
      const same = (a?: string | null, b?: string | null) => (a ?? '').trim() === (b ?? '').trim();
      return (u.addresses ?? []).findLast((a) => a.account === input.account && same(a.street1, input.street1)
        && same(a.zip, input.zip) && same(a.city, input.city))?.id ?? null;
    },
    change: async (id, input) => saved(await api.changeAddress(owner, id, input)),
    remove: async (id) => saved(await api.removeAddress(owner, id)),
  };
}

/** Eine neue Anschrift entsteht in derselben grauen Karte, in der sie danach steht. */
function FormCard({ children }: { children: React.ReactNode }) {
  return (
    <div className="kt-card">
      <span className="kt-card-ic"><MapPin aria-hidden /></span>
      <div style={{ flex: 1, minWidth: 0 }}>{children}</div>
    </div>
  );
}

/** Eine bestehende Anschrift – sie speichert sich selbst. */
function AddressRow({ book, entry, label, email, removable, loginEmail, readOnly, mapsKey }: RowProps & {
  entry: AddressEntry; label: string;
  /** Trägt diese Anschrift die Rechnungs-E-Mail? Nur im Geschäftskonto, nur die Adresse. */
  email?: boolean;
  removable?: boolean;
}) {
  const t = useT();
  const [form, setForm] = useState({ address: toAddress(entry), email: entry.email ?? '' });
  const input = (v: typeof form) => ({ ...toInput(v.address), ...(email ? { email: v.email.trim() || null } : {}) });
  // Im Entwurf gilt jede Taste sofort (`Book.typing`) – «Anlegen» gleich danach nimmt sie mit.
  const live = !!book.typing;
  const edit = (next: typeof form) => { setForm(next); if (live) void book.change(entry.id, input(next)); };
  const [error, setError] = useState('');
  const { status, errorMsg, saveNow } = useAutosaveValue(form, async (v) => {
    if (readOnly || live || !complete(v.address)) return;
    await book.change(entry.id, input(v));
  });
  const { left, watch } = useLeft();

  async function remove() {
    setError('');
    try {
      await book.remove(entry.id);
    } catch (e) {
      setError(errorText(e, t('Nicht möglich.')));
    }
  }

  return (
    <div className="ix-row flex flex-col gap-3" {...watch}>
      <fieldset disabled={readOnly} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}
        className="flex flex-col gap-3">
        <AddressField value={form.address} apiKey={mapsKey} countryOptions={countries(t)}
          showStreet2 showRegion label={label}
          onChange={(a) => edit({ ...form, address: a })} />
        {email && (
          <Field name="email" label={t('Rechnungs-E-Mail')} type="email" value={form.email} readOnly={readOnly}
            placeholder={inheritedEmail(t, loginEmail)} onEnter={saveNow}
            onChange={(v) => edit({ ...form, email: v })} />
        )}
      </fieldset>
      {!readOnly && (
        <div className="flex items-center justify-between gap-2">
          {live ? <span /> : <SaveStatusIndicator status={status} errorMsg={errorMsg} />}
          {removable && (
            <button type="button" className="erp-actbtn erp-actbtn-icon"
              data-tip={t('Lieferadresse entfernen')} aria-label={t('Lieferadresse entfernen')}
              onClick={() => void remove()}>
              <Trash2 size={14} />
            </button>
          )}
        </div>
      )}
      {left && !live && <Unsaved address={form.address} />}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** So lange (ms) wartet eine getippte Anschrift auf die nächste Taste, bevor sie entsteht. */
const NEW_PAUSE = 1200;

/** Ein Fehler, nachdem die Maske zu ist, meldet sich unten rechts. */
const report = tell('Adresse', 'Nicht gespeichert');

/**
 * Eine neue Anschrift – sie entsteht, sobald Strasse, PLZ und Ort dastehen (`lib/new-entry`): nach einer kurzen
 * Pause, ein Treffer der Adresssuche sofort. ►► **Verlassen ist kein Abbrechen** ◄◄: geht die Karte oder die Seite
 * zu, bevor die Pause um ist, entsteht sie jetzt; nur «Abbrechen» lässt sie fallen.
 */
function NewAddress({ book, account, mapsKey, label, extra, onDone, onCancel }: RowProps & {
  label: string;
  /** Was die neue Anschrift ausserdem ist (z. B. die Lieferadresse). */
  extra: Partial<AddressInput>;
  onDone: () => void;
  onCancel?: () => void;
}) {
  const [draft, setDraft] = useState<Address>({ street: '', zip: '', city: '', country: 'CH' });
  const [error, setError] = useState('');
  const t = useT();
  const { left, watch } = useLeft();
  // Die Rückrufe in einem Ref: der eine Eintrag überlebt jedes Rendern des Aufrufers.
  const call = useRef({ book, account, extra, onDone, t, shown: true });
  call.current = { ...call.current, book, account, extra, onDone, t };
  const inputOf = (a: Address): AddressInput => ({ ...toInput(a), ...call.current.extra, account: call.current.account });
  const [entry] = useState(() => createNewEntry<Address>({
    delay: NEW_PAUSE,
    add: (a) => call.current.book.add(inputOf(a)),
    update: (id, a) => call.current.book.change(id, toInput(a)),
    onDone: () => call.current.onDone(),
    onError: (e) => (call.current.shown ? setError(errorText(e, call.current.t('Nicht möglich.'))) : report(e)),
  }));

  useEffect(() => {
    call.current.shown = true;
    const stop = onLeaving(() => { void entry.flush(); });
    return () => {
      stop();
      call.current.shown = false;
      call.current.book.typing?.(call.current.account, null);
      void entry.flush();
    };
  }, [entry]);

  function change(next: Address) {
    setDraft(next);
    setError('');
    const input = inputOf(next);
    book.typing?.(account, complete(next) || addressGaps(input).length ? input : null);
    entry.change(next, complete(next));
    // Vorher leer, jetzt vollständig: ein Treffer der Suche – der wartet auf nichts.
    if (complete(next) && !draft.street && !draft.zip && !draft.city) void entry.flush();
  }

  return (
    <div className="flex flex-col gap-3" {...watch}>
      <AddressField value={draft} onChange={change} apiKey={mapsKey}
        countryOptions={countries(t)} showStreet2 showRegion label={label} />
      {onCancel && (
        <button type="button" className="kt-pill kt-pill--ghost" style={{ alignSelf: 'flex-start' }}
          onClick={() => { entry.discard(); onCancel(); }}>
          {t('Abbrechen')}
        </button>
      )}
      {left && !book.typing && <Unsaved address={draft} />}
      {error && <ErrorText msg={error} />}
    </div>
  );
}
