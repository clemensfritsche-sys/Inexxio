'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BadgeCheck, GraduationCap, PenLine, Plus, ShieldCheck, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { useAutosaveSignature } from '@/lib/use-autosave';
import { COMPETENCES } from '@/lib/vocab';
import { day, today } from '@/lib/when';
import { findStaff, type Choice } from '@/lib/find';
import { Card, SectionSep, TileRow } from '@/components/erp/detail-frame';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Hours, Register } from '@/components/erp/company-year';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';

type Rule = { skill: string; art: string };

/**
 * ►►► **Der Schluss an der Gesellschaft** (E13): welche Fähigkeit einen gültigen Nachweis braucht (R47 – ohne ihn wird
 * die Aufgabe nicht angeboten), wer Konformitätserklärungen unterschreibt (leer = der Admin) und die Garantiefälle
 * eines Jahres. Ändern darf nur der Admin. ◄◄◄
 */
export function CompanyFinish({ company, isAdmin }: { company: number; isAdmin: boolean }) {
  const q = useQuery({
    queryKey: qk.companyFinish(company),
    queryFn: ({ signal }) => api.companyFinish(company, { signal }),
    meta: { what: 'Nachweise' },
  });
  return (
    <>
      <SectionSep label="Nachweise und Betrieb" icon={BadgeCheck} jump="Nachweise" />
      <TileRow cols="6-6">
        <Card title="Fähigkeiten mit Nachweis" icon={GraduationCap} wide
          info="Eine Fähigkeit mit Nachweis (z. B. Schweissen mit Schweisszeugnis) gilt nur mit einem gültigen Dokument dieser Art an der Person.">
          {!q.data ? <Skeleton lines={3} /> : <Rules company={company} rules={q.data.rules} may={isAdmin} />}
        </Card>
        <Card title="Konformitätserklärung" icon={PenLine} wide info="Unterschreibt die hinterlegte Person, sonst der Admin.">
          {!q.data ? <Skeleton lines={2} />
            : <Signer company={company} signer={q.data.signer ?? null} otherwise={q.data.signer_default ?? null} name={q.data.signer_name ?? null} role={q.data.signer_function ?? null} may={isAdmin} />}
        </Card>
      </TileRow>
      {isAdmin
        ? <><TileRow cols="6-6"><Claims company={company} /><Hours company={company} /></TileRow><Register company={company} /></>
        : <Claims company={company} />}
    </>
  );
}

function Rules({ company, rules, may }: { company: number; rules: Rule[]; may: boolean }) {
  const qc = useQueryClient();
  const act = useAction('Nicht gespeichert.');
  const [skill, setSkill] = useState('');
  const [art, setArt] = useState('');
  const save = (next: Rule[]) => void act.run(async () => {
    qc.setQueryData(qk.companyFinish(company), await api.setProofRules(company, next));
    setSkill(''); setArt('');
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {!rules.length && <Quiet>Keine – jede Fähigkeit gilt ohne Nachweis.</Quiet>}
      {rules.map((r) => (
        <div key={r.skill} style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 13 }}>
          <strong>{r.skill}</strong><span style={{ color: 'var(--fg-3)' }}>braucht</span>{r.art}
          {may && (
            <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Entfernen" data-tip="Entfernen"
              disabled={act.busy} onClick={() => save(rules.filter((x) => x.skill !== r.skill))}><Trash2 size={13} /></button>
          )}
        </div>
      ))}
      {may && (
        <div className="erp-box">
          <Segmented value={skill} onChange={setSkill}
            options={COMPETENCES.filter((c) => !rules.some((r) => r.skill === c)).map((c) => ({ value: c, label: c }))} />
          <Field name="art" label="Art des Nachweises" value={art} onChange={setArt} maxLength={80} placeholder="Schweisszeugnis"
            info="Die Art des Dokuments an der Person, das die Fähigkeit nachweist – mit «gültig bis» am Dokument." />
          <Steady>
            <ActionButton icon={Plus} label="Hinzufügen" disabled={act.busy || !skill || !art.trim()}
              onClick={() => save([...rules, { skill, art: art.trim() }])} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function Signer({ company, signer, otherwise, name, role, may }: {
  company: number; signer: number | null; otherwise: { object_id: number; name?: string | null } | null; name: string | null; role: string | null; may: boolean;
}) {
  const qc = useQueryClient();
  const act = useAction('Nicht gespeichert.');
  const [said, setSaid] = useState(role ?? '');
  const save = (person: number | null, as: string) => act.run(async () => {
    qc.setQueryData(qk.companyFinish(company), await api.setConformitySigner(company, person, as.trim() || null));
  });
  useAutosaveSignature(said.trim(), said.trim() !== (role ?? ''), () => save(signer, said));
  const selected = signer != null ? { object_id: signer, name: name ?? '' } : null;
  return (
    <div style={{ display: 'grid', gap: 4, maxWidth: 420 }}>
      <ObjectSelect<Choice> label="Unterschreibt die Konformitätserklärung" value={signer} selected={selected}
        find={findStaff} kind="user" scanLabel="Person" emptyOption={otherwise} opens
        placeholder="Person – Nummer oder Name" disabled={!may}
        onChange={(id) => { if (id === signer) return; setSaid(''); void save(id, ''); }} />
      <Field name="function" label="Ihre Funktion auf der Erklärung" value={said} onChange={setSaid} maxLength={80} required readOnly={!may}
        placeholder="Geschäftsführung" info="Eine Pflichtangabe. Ohne sie entsteht keine Konformitätserklärung." />
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Die Garantiefälle eines Jahres – je Position mit gedecktem Stück der Auftrag und seine Minuten. */
function Claims({ company }: { company: number }) {
  const now = Number(today().slice(0, 4));
  const [year, setYear] = useState(now);
  const q = useQuery({
    queryKey: qk.claims(company, year),
    queryFn: ({ signal }) => api.companyClaims(company, year, { signal }),
    meta: { what: 'Garantiefälle' },
  });
  const years = [now - 2, now - 1, now].map((y) => ({ value: String(y), label: String(y) }));
  return (
    <Card title="Garantiefälle" icon={ShieldCheck} wide info="Positionen, die ein geliefertes Stück unter Gewährleistung oder Garantie betreffen – mit den Stunden des Auftrags.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <Segmented value={String(year)} onChange={(v) => setYear(Number(v))} options={years} />
        {!q.data ? <Skeleton lines={2} /> : !q.data.length ? <Quiet>Keine in {year}.</Quiet> : q.data.map((c) => (
          <div key={`${c.order}-${c.piece}`} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13 }}>
            <ObjId value={c.order} /><ObjId value={c.piece} /><span>{c.label}</span>
            <span style={{ color: 'var(--fg-3)' }}>{day(c.day)}</span>
            <span className="ix-tnum" style={{ marginLeft: 'auto' }}>{(c.minutes / 60).toFixed(1)} h</span>
          </div>
        ))}
      </div>
    </Card>
  );
}
