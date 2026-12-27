'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { KeyRound, Plus, X } from 'lucide-react';
import { api } from '@/lib/api';
import { identMatch, phoneMatch } from '@/lib/ident';
import { qk } from '@/lib/queries';
import { fieldOf, useAction } from '@/lib/use-action';
import { LOGIN_RULES, LOGIN_WORDS, lookup } from '@/lib/vocab';
import { SEP } from '@/lib/words';
import type { Login } from '@/types';
import { Segmented } from '@/components/erp/controls';
import { Card } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { useErpNav } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton } from '@/components/erp/ui/action';
import { Field, SelectField } from '@/components/form/field';

type Body = Parameters<typeof api.addLogin>[1];

const has = (list: readonly string[], key: string | null | undefined) => key != null && list.includes(key);
const choices = (words: Record<string, string>) => Object.entries(words).map(([value, label]) => ({ value, label }));

const isWeak = (l: Login) => l.via === 'password' && l.second === 'none';
const isOpen = (l: Login) => !l.second && !has(LOGIN_RULES.without_second, l.via);

/** ►► **Die Wahl über der Liste** ◄◄ – je Frage eine: was fällt mit Google aus, was hängt am Handy, was ist noch zu klären? */
const VIEWS: Record<string, { word: string; hint?: string; test: (l: Login) => boolean }> = {
  all: { word: 'Alle', test: () => true },
  google: { word: 'An Google', hint: 'Fällt das Google-Konto aus, kommt man auch hier nicht mehr hinein.', test: (l) => l.via === 'google' },
  phone: { word: 'Am Handy', hint: 'Diese Konten zuerst prüfen, wenn Handy oder Nummer wechselt.', test: (l) => !!l.phone || has(LOGIN_RULES.on_phone, l.second) },
  open: { word: 'Offen', hint: 'Die zweite Bestätigung fehlt oder ist noch nicht eingetragen.', test: (l) => isOpen(l) || isWeak(l) },
};

const useLogins = () => useQuery({ queryKey: qk.logins(), queryFn: ({ signal }) => api.logins({ signal }), meta: { what: 'Konten' } });

/** Wie der Anbieter nach der Anmeldung noch fragt, und an welche Nummer. */
function Second({ login: l }: { login: Login }) {
  if (has(LOGIN_RULES.elsewhere, l.via)) return <small>Zweite Bestätigung am {lookup(LOGIN_WORDS.via, l.via)}-Konto</small>;
  const warn = isWeak(l) ? 'Nur mit Passwort geschützt' : isOpen(l) ? 'Zweite Bestätigung noch offen' : null;
  const said = warn ? <span style={{ color: 'var(--warning)', fontWeight: 500 }}>{warn}</span> : lookup(LOGIN_WORDS.second, l.second);
  if (!said && !l.phone) return null;
  return <small>{said}{said && l.phone && SEP}{l.phone && <span className="ix-tnum" style={{ whiteSpace: 'nowrap' }}>{l.phone}</span>}</small>;
}

/**
 * ►►► **Welche Konten haben wir bei dieser Firma?** (U117) ◄◄◄ – womit wir dort angemeldet sind, nie ein Passwort. Hier wird
 * gepflegt; dieselben Zeilen stehen als eine Liste an der eigenen Gesellschaft (`AllLogins`). Nur für den Admin.
 */
export function CompanyLogins({ company }: { company: number }) {
  const [at, setAt] = useState<number | 'new' | null>(null);
  const q = useLogins();
  const rows = (q.data ?? []).filter((l) => l.company_object_id === company);
  return (
    <Card title="Konten" icon={KeyRound} jump info="Womit wir bei dieser Firma angemeldet sind. Passwörter und Notfallcodes gehören nicht hierher.">
      {q.isPending ? <Skeleton rows={2} label="Konten werden geladen" /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {q.data && !rows.length && at !== 'new' && <Quiet>Noch kein Konto eingetragen.</Quiet>}
          {rows.map((l) => (at === l.id
            ? <LoginForm key={l.id} company={company} login={l} onDone={() => setAt(null)} />
            : <LoginCell key={l.id} login={l} onEdit={() => setAt(l.id)} />))}
          {at === 'new'
            ? <LoginForm company={company} onDone={() => setAt(null)} />
            : <button type="button" className="kt-add" onClick={() => setAt('new')}><Plus size={16} aria-hidden />Konto</button>}
        </div>
      )}
    </Card>
  );
}

function LoginCell({ login: l, onEdit }: { login: Login; onEdit: () => void }) {
  const [sure, setSure] = useState(false);
  const { busy, error, run } = useAction('Nicht entfernt.');
  const name = l.email ?? 'ohne E-Mail';
  return (
    <div className="erp-cell" style={{ flexWrap: 'wrap', alignItems: 'center' }}>
      <button type="button" onClick={onEdit} data-tip="Konto ändern" aria-label={`Konto ${name} ändern`}
        style={{ flex: '1 1 0', minWidth: 0, padding: 0, border: 0, background: 'none', font: 'inherit', color: 'inherit', textAlign: 'left', cursor: 'pointer' }}>
        <b>{name}</b>
        <small>Anmeldung über {lookup(LOGIN_WORDS.via, l.via)}</small>
        <Second login={l} />
      </button>
      {!sure && <ActionButton icon={X} label="Entfernen" square height={36} onClick={() => setSure(true)} />}
      {sure && (
        <div style={{ flexBasis: '100%', display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
          <Quiet>Beim Anbieter löscht das nichts.</Quiet>
          <button type="button" className="erp-actbtn erp-actbtn-danger" disabled={busy}
            onClick={() => void run(() => api.removeLogin(l.company_object_id, l.id))}>Entfernen</button>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setSure(false)}>Abbrechen</button>
        </div>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Eintragen und berichtigen – dieselben vier Angaben. Was am anderen Konto gilt, steht hier nicht zur Wahl. */
function LoginForm({ company, login, onDone }: { company: number; login?: Login; onDone: () => void }) {
  const [email, setEmail] = useState(login?.email ?? '');
  const [via, setVia] = useState(login?.via ?? 'password');
  const [second, setSecond] = useState(login?.second ?? '');
  const [phone, setPhone] = useState(login?.phone ?? '');
  const [field, setField] = useState<string | null>(null);
  const { busy, error, setError, run } = useAction('Nicht gespeichert.');
  /** Wer weitertippt, hat den Satz gelesen. */
  const edit = (set: (v: string) => void) => (v: string) => { set(v); setField(null); setError(null); };
  const elsewhere = has(LOGIN_RULES.elsewhere, via);
  const asks = !has(LOGIN_RULES.without_second, via);
  const at = (name: string) => (field === name ? error : null);
  const save = () => {
    if (busy) return;
    setField(null);
    const body = { email: email.trim() || null, via, second: (asks && second) || null, phone: (!elsewhere && phone.trim()) || null } as Body;
    void run(() => (login ? api.changeLogin(company, login.id, body) : api.addLogin(company, body)), (e) => setField(fieldOf(e)))
      .then((saved) => { if (saved) onDone(); });
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16, padding: '4px 0' }}>
      <Field name="email" label="Angemeldet mit" value={email} onChange={edit(setEmail)} type="email" placeholder="E-Mail, leer wenn keine"
        autoComplete="off" autoFocus onEnter={save} error={at('email')} />
      <SelectField name="via" label="Anmeldung über" value={via} onChange={edit(setVia)} options={choices(LOGIN_WORDS.via)} />
      {asks ? (
        <SelectField name="second" label="Zweite Bestätigung" value={second} onChange={edit(setSecond)} error={at('second')}
          options={[{ value: '', label: 'Noch offen' }, ...choices(LOGIN_WORDS.second)]} />
      ) : <Quiet>{elsewhere ? `Zweite Bestätigung und Telefonnummer gelten am ${lookup(LOGIN_WORDS.via, via)}-Konto.` : 'Ein Passkey braucht keine zweite Bestätigung.'}</Quiet>}
      {!elsewhere && (
        <Field name="phone" label="Hinterlegte Telefonnummer" value={phone} onChange={edit(setPhone)} type="tel" autoComplete="off"
          placeholder="Wie sie beim Anbieter steht" onEnter={save} error={at('phone')} />
      )}
      {error && !['email', 'second', 'phone'].includes(field ?? '') && <ErrorText msg={error} />}
      <Quiet>Passwort und Notfallcodes gehören nie hierher.</Quiet>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy} onClick={save}>Speichern</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onDone}>Abbrechen</button>
      </div>
    </div>
  );
}

/**
 * ►►► **Wo haben wir überall ein Konto?** (U117) ◄◄◄ – alle Anbieter in einer Liste, an der eigenen Gesellschaft; nur lesen,
 * ein Klick öffnet den Anbieter. Gesucht wird nach Anbieter, E-Mail und Telefonnummer – auch nach einer alten.
 */
export function AllLogins() {
  const nav = useErpNav();
  const q = useLogins();
  const [text, setText] = useState('');
  const [view, setView] = useState('all');
  const all = q.data ?? [];
  const picked = lookup(VIEWS, view) ?? VIEWS.all;
  const rows = all.filter((l) => picked.test(l) && (!text.trim() || identMatch(`${l.company} ${l.email ?? ''} ${l.phone ?? ''}`, text) || phoneMatch(l.phone, text)));
  return (
    <Card title="Konten" icon={KeyRound} jump wide info="Bei welchen Firmen wir ein Konto haben und womit wir angemeldet sind. Eingetragen und geändert wird am Anbieter.">
      {q.isPending ? <Skeleton rows={3} label="Konten werden geladen" /> : !all.length ? (
        q.data && <Quiet>Noch kein Konto eingetragen. Es steht am Anbieter, zum Beispiel an der Firma Google.</Quiet>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <Field name="logins_search" label="Suchen" value={text} onChange={setText} placeholder="Anbieter, E-Mail oder Telefonnummer" autoComplete="off" />
          <Segmented value={view} onChange={setView}
            options={Object.entries(VIEWS).map(([value, v]) => ({ value, label: value === 'all' ? v.word : `${v.word} ${all.filter(v.test).length}` }))} />
          {picked.hint && <Quiet>{picked.hint}</Quiet>}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            {rows.map((l) => (
              <button key={l.id} type="button" className="erp-cell erp-login" onClick={() => nav?.(l.company_object_id)} data-tip="Anbieter öffnen">
                <b>{l.company}</b>
                <span>{l.email ?? 'ohne E-Mail'}</span>
                <div>{lookup(LOGIN_WORDS.via, l.via)}<Second login={l} /></div>
              </button>
            ))}
            {!rows.length && <Quiet>Kein Konto gefunden.</Quiet>}
          </div>
        </div>
      )}
    </Card>
  );
}
