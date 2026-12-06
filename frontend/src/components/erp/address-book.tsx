'use client';

import { useEffect, useRef, useState } from 'react';
import { MapPin, Pencil, Plus, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { Field as AField } from '@/components/form/field';
import { AddressField, type Address } from '@/components/erp/address-field';
import { ErrorText } from '@/components/erp/hints';
import { MICRO_LABEL } from '@/components/erp/fields';
import { useAutosaveValue } from '@/lib/use-autosave';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { KtField } from '@/components/form/kt-section';
import type { AddressEntry, AddressInput, UserProfile } from '@/types';
import { errorText } from '@/lib/use-action';
import { useT, type T } from '@/lib/lang';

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
const countries = (t: T): [string, string][] => [
  ['CH', t('Schweiz')], ['DE', t('Deutschland')], ['AT', t('Österreich')],
  ['FR', t('Frankreich')], ['IT', t('Italien')], ['LI', t('Liechtenstein')],
];

type Account = 'private' | 'business';

/**
 * **Der Platzhalter der Rechnungs-E-Mail** (#1042/#1043): sie ist freiwillig und fällt
 * leer auf die Login-/Kontakt-Adresse zurück – der Platzhalter nennt die **Regel**, nicht
 * nur die Adresse (sonst sähe er aus wie eine Vorbelegung).
 */
function inheritedEmail(t: T, login: string | null | undefined): string {
  return login ? t('übernimmt {mail}', { mail: login }) : t('rechnung@firma.ch');
}

export function AddressBook({ owner, account, addresses, loginEmail, readOnly, mapsKey, onSaved, cards, draft }: {
  /** `null` = die eigene Person (Konto), sonst ihre Objektnummer (ERP). */
  owner: number | null;
  account: Account;
  addresses: AddressEntry[];
  loginEmail: string;
  readOnly?: boolean;
  mapsKey: string | null | undefined;
  onSaved?: (u: UserProfile) => void;
  /** Konto (Gestaltung der Website): jede Anschrift als graue Karte – dieselben Daten, dieselben Aktionen. */
  cards?: boolean;
  /** **Im Entwurf einer neuen Person** gibt es noch keinen Datensatz: dieselbe Maske, die
   *  Anschriften bleiben im Browser und gehen mit «Anlegen» an den Dienst (`PersonCreate.addresses`). */
  draft?: (update: (list: AddressEntry[]) => AddressEntry[]) => void;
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
  const book = bookOf(owner, onSaved, draft);
  const row = { book, account, loginEmail, readOnly, mapsKey, cards };

  async function remove(id: number) {
    setError('');
    try {
      await book.remove(id);
    } catch (e) {
      setError(errorText(e, t('Nicht möglich.')));
    }
  }

  if (!main) {
    if (readOnly) return <span className="text-sm text-fg-3">{t('Keine Adresse erfasst')}</span>;
    const first = <NewAddress {...row} label={t('Rechnungsadresse')}
      extra={{ is_default_billing: true, is_default_delivery: true }} onDone={() => {}} />;
    return cards ? <FormCard>{first}</FormCard> : first;
  }

  // **Eine Liste, eine Zeile je Anschrift** – oben die Rechnungsadresse, darunter die
  // Lieferadressen. Ob es eine eigene Lieferadresse gibt, sagt die Liste selbst; wer an
  // die Rechnungsadresse liefert, sieht es am Wort.
  const lines: { a: AddressEntry; tag: string; note?: string; removable: boolean }[] = [
    { a: main, tag: delivery ? t('Rechnung') : t('Rechnung · Lieferung'), removable: false,
      note: t('Rechnung per E-Mail an {mail}', { mail: business ? main.email || loginEmail : loginEmail }) },
    ...(delivery ? [{ a: delivery, tag: t('Lieferung'), note: t('Standard'), removable: true }] : []),
    ...rest.map((a) => ({ a, tag: t('Lieferung'), removable: true })),
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: cards ? 12 : 0 }}>
      {lines.map(({ a, tag, note, removable }, i) => (
        <div key={a.id} className={cards ? 'kt-card' : undefined}
          style={cards ? undefined : { display: 'flex', gap: 16, padding: '14px 0', alignItems: 'flex-start',
            borderTop: i ? '1px solid var(--border-1)' : 'none' }}>
          {cards ? <span className="kt-card-ic"><MapPin aria-hidden /></span> : (
            <div style={{ width: 112, flexShrink: 0, paddingTop: 1 }}>
              <span style={{ ...MICRO_LABEL, display: 'inline-block', color: i ? 'var(--fg-3)' : 'var(--fg-2)',
                background: i ? 'var(--bg-2)' : 'var(--bg-3)', borderRadius: 4, padding: '3px 7px' }}>{tag}</span>
            </div>
          )}
          <div style={{ flex: 1, minWidth: 0 }}>
            {cards && editing !== a.id && <span className="kt-card-tag">{tag}</span>}
            {editing === a.id ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <AddressRow entry={a} label={cards ? tag : t('Anschrift')} email={business && a.id === main.id} {...row} />
                <button type="button" className={cards ? 'kt-pill kt-pill--ghost' : 'self-start text-xs text-accent hover:underline'}
                  style={cards ? { alignSelf: 'flex-start' } : undefined}
                  onClick={() => setEditing(null)}>{t('Fertig')}</button>
              </div>
            ) : (
              <div className={cards ? 'kt-card-text' : undefined}
                style={cards ? undefined : { font: '400 13.5px/20px var(--font-body)', color: 'var(--fg-2)' }}>
                <div style={cards ? undefined : { fontWeight: 600, color: 'var(--fg-1)' }}>{a.street1}</div>
                {a.street2 && <div>{a.street2}</div>}
                <div>{[a.zip, a.city].filter(Boolean).join(' ')} · {countries(t).find(([c]) => c === a.country)?.[1] ?? a.country}</div>
                {note && <small style={cards ? undefined : { display: 'block', fontSize: 12, color: 'var(--fg-4)', marginTop: 2 }}>{note}</small>}
              </div>
            )}
          </div>
          {!readOnly && editing !== a.id && (
            <div style={{ display: 'flex', gap: cards ? 6 : 2, flexShrink: 0 }}>
              <button type="button" className={cards ? 'kt-round' : 'erp-actbtn erp-actbtn-icon'} data-tip={t('Ändern')} aria-label={t('Ändern')}
                onClick={() => setEditing(a.id)}><Pencil size={cards ? 16 : 14} /></button>
              {removable && (
                <button type="button" className={cards ? 'kt-round' : 'erp-actbtn erp-actbtn-icon'} data-tip={t('Entfernen')} aria-label={t('Entfernen')}
                  onClick={() => void remove(a.id)}><Trash2 size={cards ? 16 : 14} /></button>
              )}
            </div>
          )}
        </div>
      ))}
      {!readOnly && (adding ? (() => {
        const add = <NewAddress {...row} label={t('Neue Lieferadresse')} extra={{ is_default_delivery: !delivery }}
          onDone={() => setAdding(false)} onCancel={() => setAdding(false)} />;
        return cards ? <FormCard>{add}</FormCard> : add;
      })() : (
        <button type="button" onClick={() => setAdding(true)}
          className={cards ? 'kt-add' : 'self-start inline-flex items-center gap-1.5 text-sm text-accent hover:underline'}
          style={cards ? undefined : { marginTop: 4 }}>
          <Plus size={cards ? 16 : 13} /> {t('Lieferadresse hinzufügen')}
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

const complete = (a: Address) => !!(a.street.trim() && a.zip.trim() && a.city.trim());

interface RowProps {
  book: Book; account: Account; loginEmail: string; readOnly?: boolean;
  mapsKey: string | null | undefined;
  /** Gestaltung des Kontos (siehe `AddressBook.cards`). */
  cards?: boolean;
}

/** **Wohin eine Änderung geht** – an den Dienst (ein Datensatz) oder in den Entwurf (noch keiner). */
interface Book {
  add(input: AddressInput): Promise<void>;
  change(id: number, input: AddressInput): Promise<void>;
  remove(id: number): Promise<void>;
}

let draftIds = 0;

function bookOf(owner: number | null, onSaved: ((u: UserProfile) => void) | undefined,
  draft: ((update: (list: AddressEntry[]) => AddressEntry[]) => void) | undefined): Book {
  if (draft) {
    return {
      // Immer auf den neuesten Stand (ein Auto-Save kommt später als der nächste Eintrag).
      add: async (input) => draft((now) => [...now, {
        id: --draftIds, account: input.account ?? 'private', street1: input.street1 ?? '',
        street2: input.street2 ?? null, zip: input.zip ?? '', city: input.city ?? '',
        region: input.region ?? null, country: input.country ?? 'CH', email: input.email ?? null,
        is_default_billing: !!input.is_default_billing, is_default_delivery: !!input.is_default_delivery,
      }]),
      change: async (id, input) => draft((now) => now.map((a) => (a.id === id ? {
        ...a, ...Object.fromEntries(Object.entries(input).filter(([, v]) => v !== undefined)),
      } : a))),
      remove: async (id) => draft((now) => now.filter((a) => a.id !== id)),
    };
  }
  const saved = (u: UserProfile) => onSaved?.(u);
  return {
    add: async (input) => saved(await api.addAddress(owner, input)),
    change: async (id, input) => saved(await api.changeAddress(owner, id, input)),
    remove: async (id) => saved(await api.removeAddress(owner, id)),
  };
}

/** Konto: eine neue Anschrift entsteht in derselben grauen Karte, in der sie danach steht. */
function FormCard({ children }: { children: React.ReactNode }) {
  return (
    <div className="kt-card">
      <span className="kt-card-ic"><MapPin aria-hidden /></span>
      <div style={{ flex: 1, minWidth: 0 }}>{children}</div>
    </div>
  );
}

/** Eine bestehende Anschrift – sie speichert sich selbst. */
function AddressRow({ book, entry, label, email, removable, loginEmail, readOnly, mapsKey,
  cards }: RowProps & {
  entry: AddressEntry; label: string;
  /** Trägt diese Anschrift die Rechnungs-E-Mail? Nur im Geschäftskonto, nur die Adresse. */
  email?: boolean;
  removable?: boolean;
}) {
  const BillField = cards ? KtField : AField;
  const t = useT();
  const [form, setForm] = useState({ address: toAddress(entry), email: entry.email ?? '' });
  const [error, setError] = useState('');
  const { status, errorMsg, saveNow } = useAutosaveValue(form, async (v) => {
    if (readOnly || !complete(v.address)) return;
    await book.change(entry.id, { ...toInput(v.address), ...(email ? { email: v.email.trim() || null } : {}) });
  });

  async function remove() {
    setError('');
    try {
      await book.remove(entry.id);
    } catch (e) {
      setError(errorText(e, t('Nicht möglich.')));
    }
  }

  return (
    <div className="ix-row flex flex-col gap-3">
      <fieldset disabled={readOnly} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}
        className="flex flex-col gap-3">
        <AddressField value={form.address} apiKey={mapsKey} countryOptions={countries(t)}
          showStreet2 showRegion label={label} look={cards ? 'kt' : 'erp'}
          onChange={(a) => setForm((p) => ({ ...p, address: a }))} />
        {email && (
          <BillField name="email" label={t('Rechnungs-E-Mail')} type="email" value={form.email} readOnly={readOnly}
            placeholder={inheritedEmail(t, loginEmail)} onEnter={saveNow}
            onChange={(v) => setForm((p) => ({ ...p, email: v }))} />
        )}
      </fieldset>
      {!readOnly && (
        <div className="flex items-center justify-between gap-2">
          <SaveStatusIndicator status={status} errorMsg={errorMsg} />
          {removable && (
            <button type="button" className="erp-actbtn erp-actbtn-icon"
              data-tip={t('Lieferadresse entfernen')} aria-label={t('Lieferadresse entfernen')}
              onClick={() => void remove()}>
              <Trash2 size={14} />
            </button>
          )}
        </div>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Eine neue Anschrift – sie entsteht, sobald Strasse, PLZ und Ort dastehen. */
function NewAddress({ book, account, mapsKey, label, extra, onDone, onCancel, cards }: RowProps & {
  label: string;
  /** Was die neue Anschrift ausserdem ist (z. B. die Lieferadresse). */
  extra: Partial<AddressInput>;
  onDone: () => void;
  onCancel?: () => void;
}) {
  const [draft, setDraft] = useState<Address>({ street: '', zip: '', city: '', country: 'CH' });
  const [error, setError] = useState('');
  const sent = useRef(false);
  const t = useT();
  // Die Rückrufe in einem Ref: ein neues Objekt je Rendern des Aufrufers soll die Pause
  // nicht neu starten – nur eine neue Eingabe tut das.
  const call = useRef({ book, account, extra, onDone });
  call.current = { book, account, extra, onDone };
  // **Einmal, und erst vollständig** – ein Treffer der Adresssuche ist es sofort, eine
  // getippte Anschrift nach einer kurzen Pause (sonst entstünde sie beim ersten Buchstaben
  // des Orts).
  useEffect(() => {
    if (sent.current || !complete(draft)) return;
    const timer = setTimeout(() => {
      sent.current = true;
      const c = call.current;
      c.book.add({ ...toInput(draft), ...c.extra, account: c.account })
        .then(() => c.onDone())
        .catch((e) => {
          sent.current = false;
          setError(errorText(e, t('Nicht möglich.')));
        });
    }, 1200);
    return () => clearTimeout(timer);
  }, [draft, t]);

  return (
    <div className="flex flex-col gap-3">
      <AddressField value={draft} onChange={setDraft} apiKey={mapsKey} look={cards ? 'kt' : 'erp'}
        countryOptions={countries(t)} showStreet2 showRegion label={label} />
      {onCancel && (
        <button type="button" className={cards ? 'kt-pill kt-pill--ghost' : 'self-start text-xs text-fg-3 hover:underline'}
          style={cards ? { alignSelf: 'flex-start' } : undefined} onClick={onCancel}>
          {t('Abbrechen')}
        </button>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}
