'use client';

import { BadgeCheck, Layers, LayoutDashboard, ListChecks, ListOrdered } from 'lucide-react';
import { formOf, type TemplateForm } from '@/lib/template-draft';
import { TEMPLATE_WORDS, lookup } from '@/lib/vocab';
import { NOTHING } from '@/lib/when';
import { WORDS, joined } from '@/lib/words';
import type { Template } from '@/types';
import { Card } from '@/components/erp/detail-frame';
import { Jump } from '@/components/erp/overview-ui';

/** So viele Schritte stehen in der schwarzen Kachel, der Rest ist eine Zeile. */
const SHOWN = 6;

/**
 * ►►► **Der Anfang der Seite einer Vorlage – die schwarze Kachel** (Kachelseite). ◄◄◄ Welche Fassung gilt, wie viele Schritte
 * sie hat, wie ein Auftrag nach ihr läuft. **Nur Auskunft** aus der jüngsten Fassung, nie aus dem Entwurf; wartet sie auf die
 * zweite Person, steht es bei der Zahl. Ein Klick springt.
 */
export function TemplateOverview({ template, dirty }: { template: Template; dirty: boolean }) {
  const f = formOf(template);
  const valid = template.versions.find((v) => v.state === 'valid');
  const waiting = template.versions.find((v) => v.state === 'waiting');
  const count = template.versions.length;
  const checks = f.steps.reduce((n, s) => n + s.checks.length, 0);
  const rest = f.steps.length - SHOWN;
  const billing = lookup(TEMPLATE_WORDS.billing, f.billing ?? '');
  return (
    <Card title="Überblick" icon={LayoutDashboard} jump dark>
      <div className="erp-duo">
        <div><span className="erp-big">{valid?.n ?? NOTHING}</span>
          <span className="erp-lab">{valid ? `gültige ${WORDS.version}` : `keine gültige ${WORDS.version}`}</span></div>
        <div><span className="erp-big">{f.steps.length}</span>
          <span className="erp-lab">{f.steps.length === 1 ? 'Schritt' : 'Schritte'}{waiting && ` in ${WORDS.version} ${waiting.n}`}</span></div>
      </div>
      <span className="erp-lab">{joined([
        lookup(TEMPLATE_WORDS.pieces, f.start), billing && (f.billing === 'deposit' && f.percent ? `${billing} (${f.percent} %)` : billing),
        f.good && lookup(TEMPLATE_WORDS.good, f.good)])}</span>
      {f.steps.length > 0 && (
        <ol className="erp-steps" style={{ margin: 0 }}>
          {f.steps.slice(0, SHOWN).map((s, i) => <li key={i}><u>{i + 1}</u><span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>{s.what}</span></li>)}
          {rest > 0 && <li><u aria-hidden>…</u>{rest === 1 ? 'ein weiterer' : `${rest} weitere`}</li>}
        </ol>
      )}
      <div className="erp-goes is-end">
        {dirty && <Jump icon={BadgeCheck} to="freigeben" value="Entwurf" word={`${WORDS.version} ${count + 1} freigeben`} />}
        {checks > 0 ? <Jump icon={ListChecks} to="schritte" value={String(checks)} word={checks === 1 ? 'Prüfpunkt' : 'Prüfpunkte'} />
          : <Jump icon={ListOrdered} to="schritte" value={String(f.steps.length)} word={f.steps.length === 1 ? 'Schritt' : 'Schritte'} />}
        <Jump icon={Layers} to="fassungen" value={String(count)} word={count === 1 ? WORDS.version : `${WORDS.version}en`} />
      </div>
    </Card>
  );
}

/** ►► **Vor der ersten Fassung** – die schwarze Kachel sagt, was noch fehlt, statt leerer Zahlen. Dieselbe Kachel im Entwurf
 *  (`form` fehlt: es gibt die Vorlage noch nicht). Schritte sind freiwillig: ohne sie läuft ein Auftrag von Start bis Schluss. ◄◄ */
export function TemplateStart({ name, form }: { name: string; form?: TemplateForm }) {
  const steps: [string, boolean][] = [
    [form ? 'Name' : 'Name und Anlegen', !!form && !!name.trim()],
    ['Verrechnung', !!form?.billing && (form.billing !== 'deposit' || !!form.percent.trim())],
    ...(form && form.start !== 'none' ? [['Schluss', !!form.good] as [string, boolean]] : []),
    [`${WORDS.version} 1 freigeben`, false],
  ];
  const now = steps.findIndex(([, done]) => !done);
  return (
    <Card title="Überblick" icon={LayoutDashboard} dark>
      <span className="erp-lab">Aufträge laufen nach der Vorlage, sobald ihre erste {WORDS.version} freigegeben ist.</span>
      <ol className="erp-steps">
        {steps.map(([word, done], i) => (
          <li key={word} className={done ? 'is-done' : i === now ? 'is-now' : undefined} aria-current={i === now ? 'step' : undefined}>
            <u>{i + 1}</u>{word}</li>))}
      </ol>
    </Card>
  );
}
