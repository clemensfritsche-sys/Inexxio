'use client';

import { useState } from 'react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { formatAmount } from '@/lib/utils';
import { YEAR_QUESTIONS, YEAR_STAFF, type YearQuestion } from '@/lib/vocab';
import type { YearEnd, YearNotes } from '@/types';
import { ErrorText } from '@/components/erp/hints';
import { NO_ERROR, rejection, YesNo, type Rejection } from '@/components/erp/pay/pay-ui';
import { Field, SelectField } from '@/components/form/field';

const QUESTIONS = Object.keys(YEAR_QUESTIONS) as YearQuestion[];
type Answers = Record<string, { yes: boolean | null; text: string }>;

/**
 * ►►► **Die Angaben zum Anhang** (OR 959c) – Fragen mit Ja oder Nein; bei Ja ein Satz, der so im Anhang steht. ◄◄◄ Nichts ist
 * vorausgewählt: ein «Nein», das niemand gesagt hat, wäre eine falsche Angabe.
 */
export function YearNotesPart({ y, year, company, locked }: { y: YearEnd; year: number; company: number; locked: boolean }) {
  const [staff, setStaff] = useState<string>(y.notes?.staff ?? '');
  const [audit, setAudit] = useState<boolean | null>(y.notes?.audit ?? null);
  const [answers, setAnswers] = useState<Answers>(() => Object.fromEntries(QUESTIONS.map((q) => {
    const had = y.notes?.answers[q];
    return [q, { yes: had?.yes ?? null, text: had?.text ?? '' }];
  })));
  const [short, setShort] = useState<Record<string, string>>(y.notes?.short ?? {});
  const [bad, setBad] = useState<Rejection>(NO_ERROR);
  const { busy, run } = useAction('Nicht gespeichert.');
  const set = (key: string, more: Partial<Answers[string]>) => setAnswers((a) => ({ ...a, [key]: { ...a[key], ...more } }));
  const ready = staff && audit !== null && QUESTIONS.every((q) => answers[q].yes === false || (answers[q].yes && answers[q].text.trim()))
    && y.loans.every((l) => short[l.account]?.trim());
  const go = async () => {
    setBad(NO_ERROR);
    const body: YearNotes = { staff: staff as YearNotes['staff'], audit: audit === true,
      answers: Object.fromEntries(QUESTIONS.map((q) => [q, { yes: answers[q].yes === true, text: answers[q].yes ? answers[q].text.trim() : '' }])),
      short: Object.fromEntries(y.loans.filter((l) => short[l.account]?.trim()).map((l) => [String(l.account), short[l.account].trim()])) };
    await run(() => api.setYearNotes(company, year, body), (e) => setBad(rejection(e, 'Nicht gespeichert.')));
  };
  return (
    <fieldset disabled={locked} style={{ border: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: 14, minWidth: 0 }}>
      <SelectField name="staff" label="Vollzeitstellen im Schnitt des Jahres" value={staff} onChange={setStaff} required error={bad.fields.staff ?? null}
        options={[{ value: '', label: 'Bitte wählen' }, ...Object.entries(YEAR_STAFF).map(([value, label]) => ({ value, label }))]} />
      <YesNo label="Verzichtet die Firma auf eine Revisionsstelle?" value={audit} onChange={setAudit} error={bad.fields.audit ?? null}
        info="So, wie es im Handelsregister steht (Opting-out)." />
      {QUESTIONS.map((q) => (
        <div key={q} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <YesNo label={YEAR_QUESTIONS[q].ask} value={answers[q].yes} onChange={(yes) => set(q, { yes })} error={bad.fields[`answers.${q}`] ?? null} />
          {answers[q].yes && <Field name={q} label={`Ein Satz dazu: ${YEAR_QUESTIONS[q].word}`} value={answers[q].text} rows={2} maxLength={500} required
            onChange={(text) => set(q, { text })} />}
        </div>
      ))}
      {y.loans.map((l) => (
        <Field key={l.account} name={`short-${l.account}`} label={`${l.name}: davon in den nächsten zwölf Monaten zurückzuzahlen`} decimals={2} currency="CHF"
          value={short[l.account] ?? ''} onChange={(v) => setShort((s) => ({ ...s, [l.account]: v }))} info={`Geschuldet sind CHF ${formatAmount(l.amount)}. Wird nichts fällig: 0.`} required
          error={bad.fields.short ?? null} />
      ))}
      {!locked && <div><button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !ready} onClick={() => void go()}>Übernehmen</button></div>}
      {bad.msg && <ErrorText msg={bad.msg} />}
    </fieldset>
  );
}
