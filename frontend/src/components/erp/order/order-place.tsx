'use client';

import { useState } from 'react';
import { FileCheck2 } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { todoChanged } from '@/lib/todo';
import { useAction } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { ASSEMBLY, INCOTERMS, lookup, type Assembly, type Incoterm } from '@/lib/vocab';
import { Label, Segmented } from '@/components/erp/controls';
import { DraftSheet } from '@/components/erp/document-draft';
import { ErrorText } from '@/components/erp/hints';
import { Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import type { OrderMoney as Money } from '@/types';

/** Die Lieferbedingung als Wort («DAP Konstanz») – leer, wenn keine gewählt ist. */
export function termWord(money: Money): string | null {
  if (!money.incoterm) return null;
  return [money.incoterm, money.incoterm_place].filter(Boolean).join(' ');
}

/** Gilt der Ort der Leistung für diesen Auftrag? Nur dann stehen Lieferbedingung und Montage da. */
export const placeShown = (money: Money) => money.abroad || !!money.incoterm;

/** Steht die Frage «Montieren wir dort?» da? (Ware ins Ausland.) */
export const assemblyAsked = (money: Money) => (money.assembly_choices?.length ?? 0) > 0;

/** Ist sie noch offen? Dann steht sie gleich da (wie das Eigentum) – Pflicht nur mit Arbeit beim Kunden; nach dem
 *  ersten Papier fragt sie niemand mehr. */
export const assemblyMissing = (money: Money) =>
  assemblyAsked(money) && !money.assembly_choices?.includes(money.assembly ?? '') && money.may_edit;

/**
 * ►►► **Lieferbedingung und Montage im Ausland** (E5 Runde 2, G) – woraus der Steuercode von Ware und Arbeit
 * folgt. Die Lieferbedingung als Knöpfe (R82: keine Auswahlliste), ihr Ort speichert selbst; «Montieren wir dort?»
 * nur mit Ware ins Ausland (`assembly_choices`), ohne Vorgabe – ohne Antwort und ohne Arbeit beim Kunden gilt «nur
 * geliefert», kein Papier wartet darauf. Gerechnet und
 * geprüft wird am Server (`PUT …/money/abroad`); eine Abweisung steht an ihrem Feld. ◄◄◄
 */
export function PlaceChoice({ order, money }: { order: number; money: Money }) {
  const qc = useQueryClient();
  const { busy, error, run } = useAction('Nicht gespeichert.');
  const [place, setPlace] = useState(money.incoterm_place ?? '');
  const term = money.incoterm && lookup(INCOTERMS, money.incoterm) ? money.incoterm as Incoterm : null;
  type Body = { incoterm: string | null; incoterm_place: string | null; assembly: Assembly | null };
  const save = (body: Body) =>
    api.setAbroad(order, body).then((res) => { qc.setQueryData(qk.orderMoney(order), res); return res; });
  const chosen = money.assembly && lookup(ASSEMBLY, money.assembly) ? money.assembly as Assembly : null;
  const current: Body = { incoterm: money.incoterm ?? null, incoterm_place: place.trim() || null, assembly: chosen };
  const { status, errorMsg } = useAutosaveValue(place, async (v) => {
    if (!money.incoterm) return;
    await save({ ...current, incoterm_place: v.trim() || null });
  });
  const pick = (patch: Partial<Body>) => void run(() => save({ ...current, ...patch }));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {placeShown(money) && (
        <div>
          {/* Mit Ausfuhr Pflicht samt Ort (E5b-2, A3) – der Satz des Servers steht am Feld (`incoterm_need`). */}
          <Label missing={money.incoterm_field === 'incoterm'}>Lieferbedingung</Label>
          <Segmented value={term ?? ''} disabled={busy}
            onChange={(v) => pick({ incoterm: v === term ? null : v })}
            options={Object.keys(INCOTERMS).map((k) => ({ value: k, label: k }))} />
          {term && <p className="ix-micro is-quiet" style={{ margin: '6px 0 0' }}>{INCOTERMS[term].label} – {INCOTERMS[term].hint}</p>}
          {money.incoterm_field === 'incoterm' && money.incoterm_need && <ErrorText msg={money.incoterm_need} />}
        </div>
      )}
      {term && (
        <div style={{ maxWidth: 320 }}>
          <Field name="incoterm_place" label="Benannter Ort" value={place} onChange={setPlace} maxLength={100}
            required={!!money.incoterm_need || money.lines.some((l) => l.tax_code === 'export')}
            error={money.incoterm_field === 'incoterm_place' && !place.trim() ? money.incoterm_need : null}
            placeholder="Konstanz" aside={<SaveStatusIndicator status={status} errorMsg={errorMsg} />} />
        </div>
      )}
      {assemblyAsked(money) && (
        <div>
          <Label missing={money.needs_assembly && assemblyMissing(money)}>Montieren wir dort?</Label>
          <Segmented value={money.assembly ?? ''} disabled={busy}
            onChange={(v) => pick({ assembly: v as Assembly })}
            options={(money.assembly_choices ?? []).map((value) => ({ value, label: lookup(ASSEMBLY, value) ?? value }))} />
          {!money.needs_assembly && !money.assembly && (
            <p className="ix-micro is-quiet" style={{ margin: '6px 0 0' }}>Ohne Antwort gilt «{ASSEMBLY.deliver}». Steckt die Montage im Preis, hier wählen.</p>
          )}
        </div>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Die Montage als Wort für die Zeile «Bedingungen». */
export const assemblyWord = (money: Money) =>
  (money.assembly && lookup(ASSEMBLY, money.assembly)) || (money.needs_assembly ? 'nicht gewählt' : ASSEMBLY.deliver);

/**
 * **Was zum Ort der Leistung zu wissen ist** – der Halt als Satz des Servers (`place_halt`), die Hinweise
 * (Ausfuhrnachweis, EXW, 48 Stunden, Unternehmerbescheinigung, fester Einbau, Fahrt) und, solange er fehlt, «Ausfuhrnachweis
 * ablegen» (Feld `money.export_proof` am Auftrag; die Aufgabe dazu steht an derselben Stelle) – gelesen mit dem Hinweis
 * `money.export_proof:<Auftrag>`: die KI liest Nummer und Datum der Veranlagungsverfügung ab (E5b-2, A5).
 */
export function PlaceNotes({ order, money }: { order: number; money: Money }) {
  const [open, setOpen] = useState(false);
  const hints = money.place_hints ?? [];
  if (!money.place_halt && !hints.length && !money.export_proof_open) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 13 }}>
      {money.place_halt && <p style={{ margin: 0, color: 'var(--warning)' }}>{money.place_halt}</p>}
      {hints.map((h) => <p key={h} style={{ margin: 0, color: 'var(--fg-3)' }}>{h}</p>)}
      {money.export_proof_open && (
        <div>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setOpen(true)}
            data-tip="Die Veranlagungsverfügung Export scannen oder als Datei ablegen">
            <FileCheck2 size={14} /> Ausfuhrnachweis ablegen</button>
        </div>
      )}
      {open && (
        <DraftSheet onCancel={() => setOpen(false)}
          seed={{ source: 'scan', art: 'Ausfuhrnachweis', hint: `money.export_proof:${order}`,
                  target: { object_id: order, part: null, field: 'money.export_proof', extra: {},
                            label: 'Ausfuhrnachweis' } }}
          onFiled={() => { setOpen(false); todoChanged(); }} />
      )}
    </div>
  );
}
