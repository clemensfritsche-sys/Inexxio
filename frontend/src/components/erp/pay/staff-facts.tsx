'use client';

/**
 * ►►► **Die Personalangaben – je Art EINE Zeile, im ERP und im Konto dieselbe.** ◄◄◄
 *
 * Was der Lohn von einer Person braucht (AHV-Nummer, Zivilstand, Lohnkonto, Kinder …), steht
 * als Kette je Art (und je Kind): **append-only**, jede Änderung ist eine neue Zeile ab ihrem
 * Stichtag (Lohn-Bauplan §6.2, `domain/staff_facts`). Die Person **meldet**, die Administration
 * **bestätigt** – erst dann gilt die Angabe. Darum hier kein Auto-Save, sondern je Angabe ein
 * «Melden» bzw. «Speichern»: ein Satz Werte ist eine Zeile.
 *
 * **Nichts von Hand**: die Arten, ihre Reihenfolge, wer sie einträgt, die Titel der Felder und
 * die Wörter jeder Auswahl kommen generiert aus `lib/vocab` (`domain/staff_facts.CATALOG`); Typ,
 * Pflicht, Beschreibung und woraus ein Feld wählt (Land, Kanton, Dokument) aus `lib/pay-schema`.
 * Übersetzt werden die Wörter über `useWords` (die Liste `STAFF_FACT_WORDS`). Geprüft wird am
 * Server; **seine Abweisung steht am Formular, das sie auslöste** (`value.<feld>` am Feld).
 */
import { useMemo, useState } from 'react';
import { Check, CircleSlash, Pencil, Plus, Trash2, Undo2 } from 'lucide-react';
import { DocumentField } from '@/components/erp/document-field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ACT_H, ActionButton, RowActions } from '@/components/erp/ui/action';
import { IbanField } from '@/components/erp/iban-field';
import { IdentText } from '@/components/erp/ident-text';
import { DayField, Field, SelectField } from '@/components/form/field';
import { ValidFrom } from '@/components/form/valid-from';
import { currentLang, useT, useWords } from '@/lib/lang';
import { STAFF_FACT_FIELDS } from '@/lib/pay-schema';
import {
  CANTONS, COUNTRIES, MARRIED, STAFF_FACT_CHOICES, STAFF_FACT_KINDS, STAFF_FACT_REQUIRED, STAFF_FACT_TITLES,
  type StaffFactKind, lookup,
} from '@/lib/vocab';
import { NOTHING, day as dayText, today } from '@/lib/when';
import type { StaffFact, StaffFactIn, StaffFactsView } from '@/types';
import { Pill, QuietButton } from '../time/time-ui';
import { NoticePreview, noticeShows, noticeValue, useNoticePreview } from './pay-notice';
import { FactLine, NO_ERROR, type Rejection, YesNo, rejection } from './pay-ui';
import { SEP } from '@/lib/words';
import { groupIban } from '@/lib/ident';

type Kind = StaffFactKind;
/** Die Felder einer Art – je Art aus dem Schema; fehlt eine Art dort, baut es nicht. */
type SchemaField = (typeof STAFF_FACT_FIELDS)[Kind][number] & { pick?: 'country' | 'canton' | 'document'; docField?: string };
const FIELDS: Record<Kind, readonly SchemaField[]> = STAFF_FACT_FIELDS;
const KINDS = Object.keys(STAFF_FACT_KINDS) as Kind[];
const PERSON = KINDS.filter((k) => STAFF_FACT_KINDS[k].by === 'person');
const ADMIN = KINDS.filter((k) => !PERSON.includes(k));   // was nur die Administration einträgt
const REQUIRED: readonly string[] = STAFF_FACT_REQUIRED;
const MARRIED_LIST: readonly string[] = MARRIED;
/** Was ab einem Tag enden kann (keine Pflichtangabe): ein Ausweis nach der Einbürgerung, der
 *  Ehegatte, die weitere Stelle. Ein Kind endet nicht – es wird höchstens entfernt. */
const ENDS: readonly Kind[] = PERSON.filter((k) => !REQUIRED.includes(k) && k !== 'church' && k !== 'child');
/** Was irrtümlich erfasst sein kann – «Entfernen» berichtigt auf «gibt es nicht». */
const REMOVES: readonly Kind[] = [...ENDS, 'child'];

type Words = (de: string) => string;

function title(w: Words, kind: Kind, key: string): string {
  const t = lookup(STAFF_FACT_TITLES[kind] as Record<string, string>, key);
  return t ? w(t) : key;
}

function choice(w: Words, kind: Kind, key: string, value: string): string {
  const table = lookup(STAFF_FACT_CHOICES as Record<string, Record<string, Record<string, string>>>, kind);
  const word = lookup(table?.[key] ?? {}, value);
  return word ? w(word) : value;
}

/** Ländernamen in der Sprache der Seite (der Browser kennt sie) – Rückfall der Code. */
function useCountries(): { name: (c: string) => string; options: { value: string; label: string }[] } {
  return useMemo(() => {
    let dn: Intl.DisplayNames | null = null;
    try { dn = new Intl.DisplayNames([currentLang()], { type: 'region' }); } catch { dn = null; }
    const name = (c: string) => { try { return dn?.of(c) ?? c; } catch { return c; } };
    const options = COUNTRIES.map((c) => ({ value: c, label: name(c) }))
      .sort((a, b) => a.label.localeCompare(b.label, currentLang()));
    return { name, options };
  }, []);
}

const CANTON_OPTIONS = CANTONS.map((c) => ({ value: c.code, label: `${c.code} – ${c.name}` }));

/** Ein Wert in einer Zeile: «verheiratet», «Schweiz, Italien», «04.05.2015 · eigenes Kind». */
function summary(kind: Kind, v: Record<string, unknown> | null, t: ReturnType<typeof useT>, w: Words,
  country: (c: string) => string): string {
  if (!v) return NOTHING;
  const parts = FIELDS[kind].flatMap((f) => {
    const x = v[f.key];
    if (x == null || x === '' || f.pick === 'document') return [];
    if (kind === 'child' && (f.key === 'first_name' || f.key === 'last_name')) return [];   // steht im Titel
    if (f.key === 'iban') return [groupIban(String(x))];
    if (f.type === 'boolean') return x ? [title(w, kind, f.key)] : kind === 'church' ? [t('kein Mitglied')] : [];
    if (f.type === 'number') return [`${title(w, kind, f.key)} ${x}`];
    if (f.type === 'date') return [`${f.key === 'born' ? '' : `${title(w, kind, f.key)} `}${dayText(String(x))}`.trim()];
    if (f.pick === 'country') return [(Array.isArray(x) ? x : [x]).map((c) => country(String(c))).join(', ')];
    if ('enum' in f) return [choice(w, kind, f.key, String(x))];
    return [String(x)];
  });
  return parts.join(SEP) || NOTHING;
}

type Draft = Record<string, string | boolean | null>;

function draftOf(kind: Kind, v: Record<string, unknown> | null): Draft {
  return Object.fromEntries(FIELDS[kind].map((f) => {
    const x = v?.[f.key];
    return [f.key, f.type === 'boolean' ? (v ? !!x : null) : x == null ? '' : Array.isArray(x) ? x.join(',') : String(x)];
  }));
}

function factValue(kind: Kind, d: Draft): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of FIELDS[kind]) {
    const x = d[f.key];
    if (f.type === 'boolean') { if (x != null) out[f.key] = x; continue; }
    const s = typeof x === 'string' ? x.trim() : '';
    if (!s) continue;
    if (f.type === 'list') out[f.key] = s.split(',').filter(Boolean);
    else if (f.type === 'integer') out[f.key] = Number(s);
    else out[f.key] = s;
  }
  return out;
}

/** Die Staatsangehörigkeiten – bis zu `max` Länder, das erste ist das im Pass. */
function CountryList({ name, label, info, value, max, required, error, onChange }: {
  name: string; label: string; info: string; value: string; max: number; required: boolean;
  error: string | null; onChange: (v: string) => void;
}) {
  const t = useT();
  const { options } = useCountries();
  const list = value ? value.split(',') : [];
  const shown = list.length < max ? [...list, ''] : list;
  const set = (i: number, c: string) => onChange(shown.map((x, j) => (j === i ? c : x)).filter(Boolean).join(','));
  return (
    <>
      {shown.map((c, i) => (
        <SelectField key={i} name={i === 0 ? name : `${name}.${i}`} label={i === 0 ? label : t('Weitere Staatsangehörigkeit')}
          info={i === 0 ? info : undefined} value={c} required={required && i === 0} onChange={(x) => set(i, x)}
          error={i === 0 ? error : null}
          options={[{ value: '', label: i === 0 ? t('Wählen …') : t('Keine weitere') }, ...options]} />
      ))}
    </>
  );
}

/** Wo ein Dokument einer Angabe hängt: am Personendatensatz, Teil `staff:<Art>[-<Schlüssel>]`. */
interface Docs { person: number }

/** Ein Feld einer Angabe – nach Typ und Auswahl aus dem Schema. */
function FactField({ kind, f, factKey, d, set, fe, docs }: {
  kind: Kind; f: SchemaField; factKey: string; d: Draft; set: (k: string, v: string | boolean) => void;
  fe: (k: string) => string | null; docs?: Docs;
}) {
  const t = useT();
  const w = useWords();
  const { options } = useCountries();
  const name = `value.${f.key}`;
  const l = title(w, kind, f.key);
  const v = String(d[f.key] ?? '');
  if (f.type === 'boolean') {
    return <YesNo label={l} info={f.description} value={d[f.key] as boolean | null} optional={f.key === 'deduct_ok'}
      onChange={(x) => set(f.key, x)} error={fe(name)} />;
  }
  if (f.type === 'date') {
    return <DayField name={name} label={l} info={f.description} value={v}
      required={f.required} onChange={(x) => set(f.key, x)} error={fe(name)} />;
  }
  if (f.pick === 'document') {
    if (!docs || !f.docField) return null;
    return (
      <div style={{ display: 'grid', gap: 4 }}>
        <DocumentField value={v ? Number(v) : null} label={STAFF_FACT_KINDS[kind].label} field={l} required={f.required}
          target={{ object_id: docs.person, part: `staff:${kind}${factKey ? `-${factKey}` : ''}`, field: f.docField,
                    extra: {}, label: STAFF_FACT_KINDS[kind].label, lock: l }}
          onChange={(doc) => set(f.key, String(doc.object_id))} />
        {fe(name) && <ErrorText msg={fe(name) as string} />}
      </div>
    );
  }
  if (f.pick === 'country' && f.type === 'list') {
    return <CountryList name={name} label={l} info={f.description} value={v} max={f.maxItems ?? 3}
      required={f.required} error={fe(name)} onChange={(x) => set(f.key, x)} />;
  }
  if (f.pick === 'country' || f.pick === 'canton' || 'enum' in f) {
    const opts = f.pick === 'country' ? options : f.pick === 'canton' ? CANTON_OPTIONS
      : ('enum' in f ? f.enum : []).map((o) => ({ value: o, label: choice(w, kind, f.key, o) }));
    return <SelectField name={name} label={l} info={f.description} value={v} required={f.required}
      onChange={(x) => set(f.key, x)} error={fe(name)} options={[{ value: '', label: t('Wählen …') }, ...opts]} />;
  }
  if (f.key === 'iban') {
    return <IbanField name={name} label={l} info={f.description} value={v} required={f.required}
      onChange={(x) => set(f.key, x)} error={fe(name)} />;
  }
  return <Field name={name} label={l} info={f.description} value={v} required={f.required}
    onChange={(x) => set(f.key, x)} error={fe(name)}
    decimals={f.type === 'integer' ? 0 : f.type === 'number' ? 2 : undefined}
    maxLength={'maxLength' in f ? f.maxLength : undefined} />;
}

type Mode = 'change' | 'correct' | 'end';

/** **Die Kündigung im Formular** – welche Felder zu ihrer Art gehören, was sie sendet und die
 *  Vorschau vom Server (nur im ERP, `pay-notice`); jede andere Art geht unverändert durch. */
function useNotice(kind: Kind, d: Draft, from: string, docs?: Docs) {
  const on = kind === 'notice' && !!docs;
  const raw = factValue(kind, d);
  const preview = useNoticePreview(docs?.person ?? 0, noticeValue(raw), on ? from || today() : '');
  const probation = !!preview.data?.probation;
  const fields: Record<string, string> = {};
  if (on && preview.error) Object.assign(fields, rejection(preview.error, '').fields);
  const p = preview.data;
  if (on && p?.problem && p.field) fields[p.field === 'valid_from' ? p.field : `value.${p.field}`] = p.problem;
  return {
    on, preview, fields,
    value: on || kind === 'notice' ? noticeValue(raw, probation) : raw,
    shows: (key: string) => kind !== 'notice' || noticeShows(key, raw, probation),
  };
}

/** **Eine Angabe eingeben** – die Felder der Art aus dem Schema, dazu der Stichtag. «Beenden»
 *  fragt nur den Tag: ab dann gibt es die Angabe nicht mehr (Wert `null`). */
function FactForm({ kind, factKey, head, mode, admin, docs, onSave, onCancel }: {
  kind: Kind; factKey: string; head: StaffFact | null; mode: Mode; admin: boolean; docs?: Docs;
  onSave: (body: StaffFactIn) => Promise<unknown>; onCancel: () => void;
}) {
  const t = useT();
  const [d, setD] = useState<Draft>(() => draftOf(kind, head && !ended(head) ? head.value ?? null : null));
  const correct = mode === 'correct';
  const end = mode === 'end';
  const [from, setFrom] = useState(correct && head ? head.valid_from : '');
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const notice = useNotice(kind, d, from, docs);
  const fe = (k: string) => {
    const bare = k.startsWith('value.') ? k.slice(6) : k;
    return err.fields[k] ?? err.fields[bare] ?? notice.fields[k] ?? null;
  };
  const set = (k: string, v: string | boolean) => setD((x) => ({ ...x, [k]: v }));
  const save = async () => {
    const e = await onSave({ kind, value: end ? null : notice.value, valid_from: from || null, key: factKey,
      replaces_id: head?.id ?? null, correction: correct });
    setErr(e ? rejection(e, t('Keine Verbindung – nicht gespeichert.')) : NO_ERROR);
  };
  const fields = FIELDS[kind].filter((f) => notice.shows(f.key));
  const shown = new Set([...(end ? [] : fields.flatMap((f) => [`value.${f.key}`, f.key])), 'valid_from']);
  return (
    <div style={{ display: 'grid', gap: 14, paddingBlock: 4 }}>
      {head && (
        <Quiet>{correct
          ? t('Berichtigen: die bisherige Angabe war falsch und gilt nie so.')
          : end ? t('Beenden: ab diesem Tag gibt es die Angabe nicht mehr, bis zum Tag davor gilt die bisherige.')
            : t('Ändern ab einem Tag: bis zum Tag davor gilt die bisherige Angabe.')}</Quiet>
      )}
      <div className="kt-grid2">
        {!end && fields.map((f) => (
          <FactField key={f.key} kind={kind} f={f} factKey={factKey} d={d} set={set} fe={fe} docs={docs} />
        ))}
        <ValidFrom word={kind === 'notice' ? 'Zugang der Kündigung' : correct ? t('Stichtag') : end ? t('Endet ab') : head ? t('Geändert ab') : t('Gilt ab')}
          value={from} onChange={setFrom} error={fe('valid_from')}
          info={t('Ab wann die Angabe gilt – zum Beispiel der Tag der Heirat. Leer = heute (ein eigenes Kind: ab Geburt).')} />
      </div>
      {notice.on && <NoticePreview preview={notice.preview.data} loading={notice.preview.isFetching}
        error={notice.preview.error} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={save}>
          <Check size={15} />{admin ? t('Speichern') : t('Melden')}</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onCancel}>{t('Abbrechen')}</button>
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
      {Object.entries(err.fields).filter(([k]) => !shown.has(k)).map(([k, m]) => <ErrorText key={k} msg={m} />)}
    </div>
  );
}

/** «Gibt es nicht» – eine Kette, die mit `null` endet (ein Kind entfernt, ein Ehegatte nicht mehr). */
const ended = (f: StaffFact) => !f.value || Object.keys(f.value).length === 0;

/** Je (Art, Schlüssel) die jüngste Zeile und die, die heute gilt. */
function chains(facts: StaffFact[]) {
  const out = new Map<string, { head: StaffFact; force: StaffFact | null }>();
  for (const f of facts) {                       // neueste zuerst
    const id = `${f.kind}:${f.key}`;
    const c = out.get(id);
    if (!c) { if (f.current) out.set(id, { head: f, force: f.in_force ? f : null }); }
    else if (!c.force && f.in_force) c.force = f;
  }
  return out;
}

/** Ein kleiner Knopf unter der Zeile – was hier zu tun ist, steht sichtbar da. */
function SmallButton({ icon: Icon, label, tip, onClick }: {
  icon: typeof Plus; label: string; tip?: string; onClick: () => void;
}) {
  return (
    <button type="button" className="erp-actbtn erp-actbtn-neutral" data-tip={tip} onClick={onClick}
      style={{ height: ACT_H.row, fontSize: 12.5 }}>
      <Icon size={13} aria-hidden />{label}</button>
  );
}

function FactRow({ kind, title: name, chain, missing, admin, open, error, onOpen, onConfirm, onRemove }: {
  kind: Kind; title: string; chain?: { head: StaffFact; force: StaffFact | null };
  missing: boolean; admin: boolean; open: boolean;
  /** Was eine Handlung an DIESER Zeile abwies (Bestätigen, Entfernen) – nur hier. */
  error: string | null;
  onOpen: (mode: Mode) => void; onConfirm: (id: number) => void;
  /** «Entfernen» = berichtigt auf «gibt es nicht» (irrtümlich erfasst). */
  onRemove?: () => void;
}) {
  const t = useT();
  const w = useWords();
  const { name: country } = useCountries();
  const head = chain?.head;
  const gone = !!head && ended(head);
  const state = !head || (gone && head.confirmed)
    ? missing ? <Pill tone="danger" label={t('Fehlt')} /> : <span style={{ color: 'var(--fg-4)' }}>{NOTHING}</span>
    : head.confirmed
      ? <Pill tone="done" label={t('Bestätigt')} tip={head.confirmed_by ? t('Bestätigt von {wer}', { wer: head.confirmed_by }) : undefined} />
      : <Pill tone="pending" label={t('Gemeldet')} tip={t('Gilt erst mit der Bestätigung der Administration.')} />;
  const old = chain?.force && chain.force.id !== head?.id && !ended(chain.force) ? chain.force : null;
  const meta = !head ? undefined : gone ? t('gibt es nicht mehr')
    : `${summary(kind, head.value ?? null, t, w, country)}${head.correction ? `${SEP}${t('berichtigt')}` : ''}`;
  return (
    <div style={{ display: 'grid', gap: 4, scrollMarginTop: 120 }} data-where-kind={`staff.${kind}`} data-todo={`staff.${kind}`}>
      <FactLine title={name} value={meta && <IdentText text={meta} />} state={state}
        date={head ? t('ab {tag}', { tag: dayText(head.valid_from) }) : undefined}
        actions={head && !open ? (
          <RowActions>
            <ActionButton icon={Pencil} label={t('Ändern ab …')} square onClick={() => onOpen('change')}
              tip={t('Ab einem Tag geändert (Heirat, Umzug, neues Konto) – bis zum Tag davor gilt die bisherige Angabe.')} />
            {!gone && (
              <ActionButton icon={Undo2} label={t('Berichtigen')} square onClick={() => onOpen('correct')}
                tip={t('Falsch erfasst – die bisherige Angabe gilt nie so.')} />
            )}
            {!gone && ENDS.includes(kind) && (
              <ActionButton icon={CircleSlash} label={t('Beenden ab …')} square onClick={() => onOpen('end')}
                tip={t('Gibt es ab einem Tag nicht mehr – bis zum Tag davor gilt die bisherige Angabe.')} />
            )}
            {onRemove && !gone && (
              <ActionButton icon={Trash2} label={t('Entfernen')} square tone="danger" onClick={onRemove}
                tip={t('Irrtümlich erfasst – für den Lohn gab es das nie.')} />
            )}
          </RowActions>
        ) : undefined} />
      {old && <Quiet>{t('Gilt bis zur Bestätigung: {wert}', { wert: summary(kind, old.value ?? null, t, w, country) })}</Quiet>}
      {!open && admin && head && !head.confirmed && (
        <div><SmallButton icon={Check} label="Bestätigen" tip="Die Meldung gilt danach, wie sie ist."
          onClick={() => onConfirm(head.id)} /></div>
      )}
      {!open && (!head || (gone && head.confirmed)) && (
        <div><SmallButton icon={Plus} label={admin ? t('Eintragen') : t('Melden')} onClick={() => onOpen('change')} /></div>
      )}
      {!open && error && <ErrorText msg={error} />}
    </div>
  );
}

/**
 * ►►► **Die Personalangaben einer Person.** ◄◄◄ `onWrite` und `onConfirm` geben `null` zurück,
 * wenn es geklappt hat, sonst die Abweisung, wie sie kam. `docs`: im ERP – dort wählt ein Feld
 * mit Dokument (Ausweis, Verfügung) über `DocumentField`; im Konto steht es nicht. `only`: nur diese
 * Arten (nach dem Austritt meldet die Person nur noch ihr Lohnkonto).
 */
export function StaffFacts({ view, onWrite, onConfirm, docs, only }: {
  view: StaffFactsView;
  onWrite: (body: StaffFactIn) => Promise<unknown>;
  onConfirm?: (id: number) => Promise<unknown>;
  docs?: Docs;
  only?: Kind[];
}) {
  const t = useT();
  const w = useWords();
  const admin = view.may_admin;
  const [open, setOpenState] = useState<{ id: string; mode: Mode } | null>(null);
  // Eine Abweisung einer Zeilen-Handlung gehört an ihre Zeile – und geht, sobald etwas anderes geöffnet wird.
  const [err, setErr] = useState<{ id: string; msg: string } | null>(null);
  const setOpen = (o: { id: string; mode: Mode } | null) => { setErr(null); setOpenState(o); };
  const all = chains(view.facts);
  const missing = new Set(view.missing.map((m) => m.key));
  const civil = all.get('civil_status:')?.head.value?.status;
  const nat = all.get('nationality:')?.head.value?.countries;
  const swiss = Array.isArray(nat) && nat[0] === 'CH';
  const children = [...all.entries()].filter(([id]) => id.startsWith('child:'))
    .map(([, c]) => c).filter((c) => !(ended(c.head) && c.head.confirmed)).sort((a, b) => Number(a.head.key) - Number(b.head.key));
  const show = (k: Kind) => all.has(`${k}:`) || missing.has(`staff.${k}`)
    || (k === 'permit' ? !swiss : k === 'spouse' ? MARRIED_LIST.includes(String(civil)) : true);
  const said = (e: unknown) => rejection(e, t('Keine Verbindung – nicht gespeichert.'));
  const save = async (body: StaffFactIn) => {
    const e = await onWrite(body);
    if (!e) setOpen(null);
    return e;
  };
  const confirm = (id: string) => async (fact: number) => {
    const e = onConfirm ? await onConfirm(fact) : null;
    const r = e ? said(e) : null;
    setErr(r ? { id, msg: r.msg ?? Object.values(r.fields)[0] ?? '' } : null);
  };
  const remove = (id: string, kind: Kind, c: StaffFact) => async () => {
    const e = await onWrite({ kind, key: c.key, value: null, correction: true, replaces_id: c.id });
    const r = e ? said(e) : null;
    setErr(r ? { id, msg: r.msg ?? Object.values(r.fields)[0] ?? '' } : null);
  };
  const row = (kind: Kind, key: string, name: string, id = `${kind}:${key}`) => {
    const chain = all.get(id);
    return (
      <div key={id} style={{ display: 'grid', gap: 8 }}>
        <FactRow kind={kind} title={name} chain={chain} missing={missing.has(`staff.${kind}`)}
          admin={admin} open={open?.id === id} error={err?.id === id ? err.msg : null}
          onOpen={(mode) => setOpen({ id, mode })} onConfirm={confirm(id)}
          onRemove={REMOVES.includes(kind) && chain ? remove(id, kind, chain.head) : undefined} />
        {open?.id === id && <FactForm key={open.mode} kind={kind} factKey={key} head={chain?.head ?? null}
          mode={open.mode} admin={admin} docs={docs} onSave={save} onCancel={() => setOpen(null)} />}
      </div>
    );
  };
  const label = (k: Kind) => w(STAFF_FACT_KINDS[k].label);
  const childName = (c: StaffFact) => ended(c) ? t('entfernt') : `${String(c.value?.first_name ?? '')} ${String(c.value?.last_name ?? '')}`.trim();
  if (only) return <div style={{ display: 'grid', gap: 14 }}>{only.map((k) => row(k, '', label(k)))}</div>;
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      {missing.has('date_of_birth') && (
        <Quiet>{t('Das Geburtsdatum fehlt – es steht bei der Person (Stammdaten).')}</Quiet>
      )}
      {view.warnings.map((x) => <Quiet key={x}><span style={{ color: 'var(--warning)' }}>{x}</span></Quiet>)}
      {PERSON.filter((k) => !STAFF_FACT_KINDS[k].keyed && show(k)).map((k) => row(k, '', label(k)))}
      {children.map((c) => row('child', c.head.key, `${label('child')} ${c.head.key}${SEP}${childName(c.head)}`))}
      {open?.id === 'child:new'
        ? row('child', '', label('child'), 'child:new')
        : <QuietButton icon={Plus} label={t('Kind hinzufügen')} onClick={() => setOpen({ id: 'child:new', mode: 'change' })}
            tip={t('Jedes Kind, für das Familienzulagen in Frage kommen – auch Stief- und Pflegekinder.')} />}
      {admin && (
        <>
          <div style={{ height: 1, background: 'var(--border-1)' }} />
          <Quiet>Nur die Administration – aus der Verfügung der Familienausgleichskasse, der Beitragsliste der
            Pensionskasse und dem Tarif der Quellensteuer.</Quiet>
          {children.map((c) => row('allowance', c.head.key, `${STAFF_FACT_KINDS.allowance.label}${SEP}${childName(c.head)}`))}
          {ADMIN.filter((k) => !STAFF_FACT_KINDS[k].keyed && (k !== 'qst_tariff' || view.qst_liable || all.has('qst_tariff:')))
            .map((k) => row(k, '', STAFF_FACT_KINDS[k].label))}
          {view.canton_problem && <Quiet>{view.canton_problem}</Quiet>}
        </>
      )}
    </div>
  );
}
