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
 * Felder, Typen und Beschreibungen kommen aus dem Backend (`lib/pay-schema`, generiert); hier
 * stehen nur die Beschriftungen und Wörter – getippt gegen die generierten Schlüssel. Geprüft
 * wird am Server; **seine Abweisung steht am Feld** (`value.<feld>`). Die Wörter gehen durch
 * `t()`: das Konto sieht die Person in ihrer Sprache, die Beschreibungen (Hover) bleiben deutsch.
 */
import { useState } from 'react';
import { Check, Pencil, Plus, Trash2, Undo2 } from 'lucide-react';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ACT_H, ActionButton, RowActions } from '@/components/erp/module-ui';
import { DayField, Field, SelectField } from '@/components/form/field';
import { type T, useT } from '@/lib/lang';
import { STAFF_FACT_FIELDS } from '@/lib/pay-schema';
import { NOTHING, day as dayText } from '@/lib/when';
import type { StaffFact, StaffFactIn, StaffFactsView } from '@/types';
import { Pill, QuietButton } from '../time/time-ui';
import { FactLine, NO_ERROR, type Rejection, YesNo, rejection } from './pay-ui';

type Kind = keyof typeof STAFF_FACT_FIELDS;
type FieldOf<K extends Kind> = (typeof STAFF_FACT_FIELDS)[K][number];
type Labels = { [K in Kind]: { _: string } & Record<FieldOf<K>['key'], string> };

/** Was die Person selbst meldet – in dieser Reihenfolge; danach, was nur der Admin einträgt. */
const PERSON: Kind[] = ['ahv_nr', 'sex', 'civil_status', 'nationality', 'permit', 'iban', 'church',
  'spouse', 'other_employment', 'child'];
const ADMIN: Kind[] = ['allowance', 'bvg', 'qst_tariff', 'sick_days_taken'];
const MARRIED = ['married', 'registered'];

/** Die Beschriftungen (`_` = die Art) – mit `t`, damit das Konto sie übersetzt; was nur der Admin
 *  einträgt, bleibt deutsch wie das ERP. */
const labels = (t: T): Labels => ({
  ahv_nr: { _: t('AHV-Nummer'), number: t('AHV-Nummer') },
  sex: { _: t('Geschlecht'), sex: t('Geschlecht') },
  civil_status: { _: t('Zivilstand'), status: t('Zivilstand') },
  nationality: { _: t('Staatsangehörigkeit'), countries: t('Staatsangehörigkeiten (ISO-2, mit Komma)') },
  permit: { _: t('Ausländerausweis'), kind: t('Art des Ausweises'), valid_until: t('Gültig bis'),
    document_id: t('Dokument (Objektnummer)') },
  church: { _: t('Kirchensteuer'), member: t('Mitglied einer Landeskirche') },
  iban: { _: t('Lohnkonto'), iban: t('IBAN'), holder: t('Kontoinhaber (wenn nicht ich)') },
  child: { _: t('Kind'), first_name: t('Vorname'), last_name: t('Name'), born: t('Geburtsdatum'),
    country: t('Wohnland (ISO-2)'), ahv_nr: t('AHV-Nummer des Kindes'), relation: t('Beziehung') },
  spouse: { _: t('Ehegatte'), swiss_or_c: t('Schweizer Pass oder Niederlassung C'),
    employed: t('Erwerbstätig'), work_country: t('Arbeitsland (ISO-2)'), work_canton: t('Arbeitskanton') },
  other_employment: { _: t('Weitere Erwerbstätigkeit'), pensum: t('Pensum anderswo (%)'),
    replacement_pensum: t('Ersatzeinkommen (%)') },
  allowance: { _: 'Familienzulage', kind: 'Art', amount: 'Differenzbetrag je Monat', until: 'Bis',
    disabled: 'Erwerbsunfähig', document_id: 'Verfügung (Objektnummer)' },
  bvg: { _: 'Beitrag Pensionskasse', employee: 'Anteil Person je Monat', employer: 'Anteil Firma je Monat',
    provisional: 'Vorläufig' },
  qst_tariff: { _: 'Quellensteuer-Tarif', code: 'Tarifcode', canton: 'Kanton' },
  sick_days_taken: { _: 'Krankheitstage bei Steiner', days: 'Tage' },
});

/** Die Wörter einer Auswahl – je `<Art>.<Feld>` der Wert → Wort; Unbekanntes zeigt den Wert. */
const choices = (t: T): Record<string, Record<string, string>> => ({
  'sex.sex': { female: t('weiblich'), male: t('männlich') },
  'civil_status.status': { single: t('ledig'), married: t('verheiratet'), registered: t('eingetragene Partnerschaft'),
    separated: t('getrennt'), divorced: t('geschieden'), dissolved: t('aufgelöste Partnerschaft'), widowed: t('verwitwet') },
  'permit.kind': { B: t('B – Aufenthalt'), C: t('C – Niederlassung'), Ci: t('Ci – Familie von Diplomaten'),
    L: t('L – Kurzaufenthalt'), G: t('G – Grenzgänger'), F: t('F – vorläufig aufgenommen'),
    N: t('N – Asylsuchende'), S: t('S – Schutzstatus') },
  'child.relation': { own: t('eigenes Kind'), step: t('Stiefkind'), foster: t('Pflegekind') },
  'allowance.kind': { child: 'Kinderzulage', education: 'Ausbildungszulage', difference: 'Differenzzahlung',
    none: 'Keine Zulage' },
});

const fieldsOf = (kind: Kind) => STAFF_FACT_FIELDS[kind] as readonly FieldOf<Kind>[];
const word = (table: Record<string, string> | undefined, v: string) =>
  (table && Object.prototype.hasOwnProperty.call(table, v) ? table[v] : v);
const label = (L: Labels, kind: Kind, key: string) => (L[kind] as Record<string, string>)[key] ?? key;

/** Ein Wert in einer Zeile: «verheiratet», «CH, IT», «Lea Muster · 04.05.2015». */
function summary(kind: Kind, v: Record<string, unknown>, t: T, L: Labels, C: ReturnType<typeof choices>): string {
  const parts = fieldsOf(kind).flatMap((f) => {
    const x = v[f.key];
    if (x == null || x === '' || f.key === 'document_id') return [];
    if (kind === 'child' && (f.key === 'first_name' || f.key === 'last_name')) return [];   // steht im Titel
    if (f.key === 'iban') return [String(x).replace(/\s+/g, '').replace(/(.{4})(?=.)/g, '$1 ')];
    if (f.type === 'boolean') return x ? [label(L, kind, f.key)] : kind === 'church' ? [t('kein Mitglied')] : [];
    if (f.type === 'date') return [`${f.key === 'born' ? '' : `${label(L, kind, f.key)} `}${dayText(String(x))}`.trim()];
    if (Array.isArray(x)) return [x.join(', ')];
    if ('enum' in f) return [word(C[`${kind}.${f.key}`], String(x))];
    return [String(x)];
  });
  return parts.join(' · ') || NOTHING;
}

/** Der Wert als Text im Formular. */
function asText(x: unknown): string {
  if (x == null) return '';
  if (Array.isArray(x)) return x.join(', ');
  return String(x);
}

type Draft = Record<string, string | boolean | null>;

function draftOf(kind: Kind, v: Record<string, unknown> | null): Draft {
  return Object.fromEntries(fieldsOf(kind).map((f) => [f.key,
    f.type === 'boolean' ? (v ? !!v[f.key] : null) : asText(v?.[f.key])]));
}

function factValue(kind: Kind, d: Draft): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of fieldsOf(kind)) {
    const x = d[f.key];
    if (f.type === 'boolean') { if (x != null) out[f.key] = x; continue; }
    const s = typeof x === 'string' ? x.trim() : '';
    if (!s) continue;
    if (f.type === 'list') out[f.key] = s.split(/[\s,;]+/).filter(Boolean).map((c) => c.toUpperCase());
    else out[f.key] = s;
  }
  return out;
}

/** **Eine Angabe eingeben** – die Felder der Art aus dem Schema, dazu «Gilt ab». */
function FactForm({ kind, factKey, head, mode, admin, onSave, onCancel }: {
  kind: Kind; factKey: string; head: StaffFact | null; mode: Mode; admin: boolean;
  onSave: (body: StaffFactIn) => Promise<unknown>; onCancel: () => void;
}) {
  const t = useT();
  const L = labels(t);
  const C = choices(t);
  const [d, setD] = useState<Draft>(() => draftOf(kind, head && !ended(head) ? head.value : null));
  const correct = mode === 'correct';
  const [from, setFrom] = useState(correct && head ? head.valid_from : '');
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const fe = (k: string) => err.fields[k] ?? null;
  const set = (k: string, v: string | boolean) => setD((x) => ({ ...x, [k]: v }));
  const save = async () => {
    const e = await onSave({ kind, value: factValue(kind, d), valid_from: from || null, key: factKey,
      replaces_id: head?.id ?? null, correction: correct });
    setErr(e ? rejection(e, t('Keine Verbindung – nicht gespeichert.')) : NO_ERROR);
  };
  const shown = new Set([...fieldsOf(kind).map((f) => `value.${f.key}`), 'valid_from']);
  return (
    <div style={{ display: 'grid', gap: 14, paddingBlock: 4 }}>
      {head && (
        <Quiet>{correct
          ? t('Berichtigen: die bisherige Angabe war falsch und gilt nie so.')
          : t('Ändern ab einem Tag: bis zum Tag davor gilt die bisherige Angabe.')}</Quiet>
      )}
      <div className="kt-grid2">
        {fieldsOf(kind).map((f) => {
          if (f.key === 'document_id' && !admin) return null;
          const name = `value.${f.key}`;
          const l = label(L, kind, f.key);
          if (f.type === 'boolean') {
            return <YesNo key={f.key} label={l} info={f.description} value={d[f.key] as boolean | null}
              onChange={(v) => set(f.key, v)} error={fe(name)} />;
          }
          const v = String(d[f.key] ?? '');
          if (f.type === 'date') {
            return <DayField key={f.key} name={name} label={l} info={f.description} value={v}
              required={f.required} onChange={(x) => set(f.key, x)} error={fe(name)} />;
          }
          if ('enum' in f) {
            const words = C[`${kind}.${f.key}`];
            return <SelectField key={f.key} name={name} label={l} info={f.description} value={v} required={f.required}
              onChange={(x) => set(f.key, x)} error={fe(name)}
              options={[{ value: '', label: t('Wählen …') }, ...f.enum.map((o) => ({ value: o, label: word(words, o) }))]} />;
          }
          return <Field key={f.key} name={name} label={l} info={f.description} value={v} required={f.required}
            onChange={(x) => set(f.key, x)} error={fe(name)}
            decimals={f.type === 'integer' ? 0 : f.type === 'number' ? 2 : undefined}
            maxLength={'maxLength' in f ? f.maxLength : undefined} />;
        })}
        <DayField name="valid_from" label={correct ? t('Stichtag') : head ? t('Geändert ab') : t('Gilt ab')} value={from} onChange={setFrom} error={fe('valid_from')}
          placeholder={t('heute')}
          info={t('Ab wann die Angabe gilt – zum Beispiel der Tag der Heirat. Leer = heute (ein eigenes Kind: ab Geburt).')} />
      </div>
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

type Mode = 'change' | 'correct';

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

function FactRow({ kind, title, chain, missing, admin, open, onOpen, onConfirm, onRemove }: {
  kind: Kind; title: string; chain?: { head: StaffFact; force: StaffFact | null };
  missing: boolean; admin: boolean; open: boolean; onOpen: (mode: Mode) => void; onConfirm: (id: number) => void;
  /** Nur ein Kind: «Entfernen» = berichtigt auf «gibt es nicht». */
  onRemove?: () => void;
}) {
  const t = useT();
  const L = labels(t);
  const C = choices(t);
  const head = chain?.head;
  const gone = !!head && ended(head);
  const state = !head || (gone && head.confirmed)
    ? missing ? <Pill tone="danger" label={t('Fehlt')} /> : <span style={{ color: 'var(--fg-4)' }}>{NOTHING}</span>
    : head.confirmed
      ? <Pill tone="done" label={t('Bestätigt')} tip={head.confirmed_by ? t('Bestätigt von {wer}', { wer: head.confirmed_by }) : undefined} />
      : <Pill tone="pending" label={t('Gemeldet')} tip={t('Gilt erst mit der Bestätigung der Administration.')} />;
  const old = chain?.force && chain.force.id !== head?.id && !ended(chain.force) ? chain.force : null;
  const meta = !head ? undefined : gone ? t('gibt es nicht mehr')
    : `${summary(kind, head.value, t, L, C)}${head.correction ? ` · ${t('berichtigt')}` : ''}`;
  return (
    <div style={{ display: 'grid', gap: 4 }} data-where-kind={`staff.${kind}`}>
      <FactLine title={title} value={meta} state={state}
        date={head ? t('ab {tag}', { tag: dayText(head.valid_from) }) : undefined}
        actions={head && !open ? (
          <RowActions>
            <ActionButton icon={Pencil} label={t('Ändern ab …')} square onClick={() => onOpen('change')}
              tip={t('Ab einem Tag geändert (Heirat, Umzug, neues Konto) – bis zum Tag davor gilt die bisherige Angabe.')} />
            {!gone && (
              <ActionButton icon={Undo2} label={t('Berichtigen')} square onClick={() => onOpen('correct')}
                tip={t('Falsch erfasst – die bisherige Angabe gilt nie so.')} />
            )}
            {onRemove && !gone && (
              <ActionButton icon={Trash2} label={t('Entfernen')} square tone="danger" onClick={onRemove}
                tip={t('Irrtümlich erfasst – das Kind gibt es für den Lohn nicht.')} />
            )}
          </RowActions>
        ) : undefined} />
      {old && <Quiet>{t('Gilt bis zur Bestätigung: {wert}', { wert: summary(kind, old.value, t, L, C) })}</Quiet>}
      {!open && admin && head && !head.confirmed && (
        <div><SmallButton icon={Check} label="Bestätigen" tip="Die Meldung gilt danach, wie sie ist."
          onClick={() => onConfirm(head.id)} /></div>
      )}
      {!open && (!head || (gone && head.confirmed)) && (
        <div><SmallButton icon={Plus} label={admin ? t('Eintragen') : t('Melden')} onClick={() => onOpen('change')} /></div>
      )}
    </div>
  );
}

/**
 * ►►► **Die Personalangaben einer Person.** ◄◄◄ `onWrite` und `onConfirm` geben `null` zurück,
 * wenn es geklappt hat, sonst die Abweisung, wie sie kam.
 */
export function StaffFacts({ view, onWrite, onConfirm }: {
  view: StaffFactsView;
  onWrite: (body: StaffFactIn) => Promise<unknown>;
  onConfirm?: (id: number) => Promise<unknown>;
}) {
  const t = useT();
  const L = labels(t);
  const admin = view.may_admin;
  const [open, setOpen] = useState<{ id: string; mode: Mode } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const all = chains(view.facts);
  const missing = new Set(view.missing.map((m) => m.key));
  const civil = all.get('civil_status:')?.head.value?.status;
  const nat = all.get('nationality:')?.head.value?.countries;
  const swiss = Array.isArray(nat) && nat[0] === 'CH';
  const children = [...all.entries()].filter(([id]) => id.startsWith('child:'))
    .map(([, c]) => c).filter((c) => !(ended(c.head) && c.head.confirmed)).sort((a, b) => Number(a.head.key) - Number(b.head.key));
  const show = (k: Kind) => all.has(`${k}:`) || missing.has(`staff.${k}`)
    || (k === 'permit' ? !swiss : k === 'spouse' ? MARRIED.includes(String(civil)) : true);
  const save = async (body: StaffFactIn) => {
    const e = await onWrite(body);
    if (!e) setOpen(null);
    return e;
  };
  const confirm = async (id: number) => {
    const e = onConfirm ? await onConfirm(id) : null;
    setErr(e ? rejection(e, t('Keine Verbindung – nicht gespeichert.')).msg ?? Object.values(rejection(e, '').fields)[0] : null);
  };
  const remove = async (c: StaffFact) => {
    const e = await onWrite({ kind: 'child', key: c.key, value: null, correction: true, replaces_id: c.id });
    setErr(e ? rejection(e, t('Keine Verbindung – nicht gespeichert.')).msg ?? Object.values(rejection(e, '').fields)[0] : null);
  };
  const row = (kind: Kind, key: string, title: string, id = `${kind}:${key}`) => {
    const chain = all.get(id);
    return (
      <div key={id} style={{ display: 'grid', gap: 8 }}>
        <FactRow kind={kind} title={title} chain={chain} missing={missing.has(`staff.${kind}`)}
          admin={admin} open={open?.id === id} onOpen={(mode) => setOpen({ id, mode })} onConfirm={confirm}
          onRemove={kind === 'child' && chain ? () => void remove(chain.head) : undefined} />
        {open?.id === id && <FactForm key={open.mode} kind={kind} factKey={key} head={chain?.head ?? null}
          mode={open.mode} admin={admin} onSave={save} onCancel={() => setOpen(null)} />}
      </div>
    );
  };
  const childName = (c: StaffFact) => ended(c) ? t('entfernt') : `${String(c.value.first_name ?? '')} ${String(c.value.last_name ?? '')}`.trim();
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      {missing.has('date_of_birth') && (
        <Quiet>{t('Das Geburtsdatum fehlt – es steht bei der Person (Stammdaten).')}</Quiet>
      )}
      {view.warnings.map((w) => <Quiet key={w}><span style={{ color: 'var(--warning)' }}>{w}</span></Quiet>)}
      {PERSON.filter((k) => k !== 'child' && show(k)).map((k) => row(k, '', L[k]._))}
      {children.map((c) => row('child', c.head.key, `${L.child._} ${c.head.key} · ${childName(c.head)}`))}
      {open?.id === 'child:new'
        ? row('child', '', L.child._, 'child:new')
        : <QuietButton icon={Plus} label={t('Kind hinzufügen')} onClick={() => setOpen({ id: 'child:new', mode: 'change' })}
            tip={t('Jedes Kind, für das Familienzulagen in Frage kommen – auch Stief- und Pflegekinder.')} />}
      {admin && (
        <>
          <div style={{ height: 1, background: 'var(--border-1)' }} />
          <Quiet>Nur die Administration – aus der Verfügung der Familienausgleichskasse, der Beitragsliste der
            Pensionskasse und dem Tarif der Quellensteuer.</Quiet>
          {children.map((c) => row('allowance', c.head.key, `${L.allowance._} · ${childName(c.head)}`))}
          {ADMIN.filter((k) => k !== 'allowance' && (k !== 'qst_tariff' || view.qst_liable || all.has('qst_tariff:')))
            .map((k) => row(k, '', L[k]._))}
          {view.canton_problem && <Quiet>{view.canton_problem}</Quiet>}
        </>
      )}
      {err && <ErrorText msg={err} />}
    </div>
  );
}
