'use client';

import { useState, type ReactNode } from 'react';
import { ListChecks, Plus } from 'lucide-react';
import { emptyStep, type StepForm, type TemplateForm } from '@/lib/template-draft';
import { templateLine } from '@/lib/template-line';
import type { Point } from '@/lib/order-line';
import { TEMPLATE_WORDS, lookup } from '@/lib/vocab';
import { Card } from '@/components/erp/detail-frame';
import { Line, LineCap, LineLink, LinePoint } from '@/components/erp/flow-line';
import { Quiet } from '@/components/erp/hints';
import { Field } from '@/components/form/field';
import type { Refused } from './template-flow';
import { FinishChoice, StepEditor } from './template-steps';

/** Was ein Geldpunkt am Auftrag heisst – gestellt wird dort, nie hier. */
const MONEY_SAID: Partial<Record<Point['kind'], string>> = {
  offer: 'Das Büro stellt die Offerte am Auftrag. Bis zum Ja beginnt kein Schritt.',
  invoice: 'Das Büro stellt die Rechnung am Auftrag, wenn die Arbeit gemacht ist.',
  paid: 'Mit der Zahlung ist der Auftrag abgeschlossen.',
};

/**
 * ►►► **Dieselbe Linie zum Bearbeiten** ◄◄◄ – was hier steht, erscheint so am Auftrag. Ein Tipp öffnet einen Punkt: ein Schritt mit
 * allen Feldern, die Anzahlung mit ihrem Anteil, der Schluss mit Ziel und Papieren. «+» zwischen zwei Punkten fügt dort einen
 * Schritt ein.
 */
export function TemplateLine({ form, setForm, may, refused, hint }: {
  form: TemplateForm; setForm: (f: TemplateForm) => void; may: boolean; refused: Refused;
  /** Der Hinweis der jüngsten Fassung, solange nichts geändert ist. */
  hint: string | null;
}) {
  const { steps } = form;
  // Jeder Schritt behält beim Verschieben seine Klappe; nach «Verwerfen» (andere Anzahl) beginnt die Zählung neu.
  const [ids, setIds] = useState(() => steps.map((_, i) => i));
  const [added, setAdded] = useState<number | null>(null);
  const keys = ids.length === steps.length ? ids : steps.map((_, i) => i);
  const put = (next: StepForm[], order: number[]) => { setIds(order); setForm({ ...form, steps: next }); };
  const add = (at: number) => {
    const id = Math.max(-1, ...keys) + 1;
    setAdded(id);
    put([...steps.slice(0, at), emptyStep(), ...steps.slice(at)], [...keys.slice(0, at), id, ...keys.slice(at)]);
  };
  const move = (from: number, to: number) => {
    const shift = <T,>(list: T[]) => { const l = [...list]; l.splice(to, 0, ...l.splice(from, 1)); return l; };
    put(shift(steps), shift(keys));
  };
  const points = templateLine(form, hint);
  const first = points.findIndex((p) => p.kind === 'step' || p.kind === 'out' || p.kind === 'invoice');
  /** Der Platz eines neuen Schritts im Stück Linie vor diesem Punkt; `null`: hier gehört keiner hin. */
  const slot = (i: number): number | null => {
    if (!may || i < (first < 0 ? points.length : first) || (i > 0 && ['out', 'invoice', 'paid'].includes(points[i - 1].kind))) return null;
    return points.slice(0, i).filter((p) => p.kind === 'step').length;
  };
  const link = (i: number) => {
    const at = slot(i);
    return <LineLink lock={points[i - 1]?.lock}>{at != null && <Insert last={at === steps.length} onClick={() => add(at)} />}</LineLink>;
  };
  const body = (p: Point, i: number): ReactNode => {
    if (p.kind === 'step') {
      return <StepEditor i={i} step={steps[i]} count={steps.length} may={may} error={refused} onMove={(to) => move(i, to)}
        onChange={(s) => setForm({ ...form, steps: steps.map((x, j) => (j === i ? s : x)) })}
        onRemove={() => put(steps.filter((_, j) => j !== i), keys.filter((_, j) => j !== i))} />;
    }
    if (p.kind === 'out') {
      return <FinishChoice good={form.good} papers={form.papers} may={may} error={refused.field?.startsWith('content.finish') ? refused.msg : null}
        onChange={(good, papers) => setForm({ ...form, good, papers })} />;
    }
    if (p.kind === 'deposit') {
      return <div style={{ maxWidth: 240 }}><Field name="deposit_percent" label="Anzahlung (%)" value={form.percent} decimals={0} required readOnly={!may}
        onChange={(percent) => setForm({ ...form, percent })}
        info="Der Anteil am Total brutto, ganze Zahl 1–100 – vorbelegt in der Offerte, die Anzahlungsrechnung übernimmt sie." /></div>;
    }
    return <Quiet>{MONEY_SAID[p.kind]}</Quiet>;
  };
  return (
    <Card title="Ablauf" icon={ListChecks} jump anchor="schritte"
      info="So sieht der Auftrag aus, der nach dieser Vorlage läuft. Tippen Sie auf einen Punkt, um ihn zu ändern; es gilt erst mit der nächsten Fassung.">
      <Line label="Ablauf der Vorlage" asides={points.some((p) => p.aside.length > 0)} wide>
        <LineCap done>{lookup(TEMPLATE_WORDS.pieces, form.start) ?? 'Start'}</LineCap>
        {points.map((p, i) => {
          const n = p.kind === 'step' ? p.n! - 1 : i;
          return (
            <Stop key={p.kind === 'step' ? `step:${keys[n]}` : p.key} link={link(i)}>
              <LinePoint point={p} field={FIELD[p.kind] ?? (p.kind === 'step' ? `content.steps.${n}` : undefined)}
                start={p.kind === 'step' ? keys[n] === added : p.kind === 'deposit' && !!p.loud}>{() => body(p, n)}</LinePoint>
            </Stop>
          );
        })}
        {link(points.length)}
        <LineCap done={false}>Fertig</LineCap>
      </Line>
    </Card>
  );
}

/** Wohin eine Abweisung springt (`useRefused`). */
const FIELD: Partial<Record<Point['kind'], string>> = { deposit: 'content.deposit_percent', out: 'content.finish' };

const Stop = ({ link, children }: { link: ReactNode; children: ReactNode }) => <>{link}{children}</>;

/** Das «+» auf der Linie – nach dem letzten Schritt mit Wort. */
function Insert({ last, onClick }: { last: boolean; onClick: () => void }) {
  return (
    <button type="button" className={last ? 'erp-path-add has-word' : 'erp-path-add'} aria-label={last ? undefined : 'Schritt hier einfügen'} data-tip={last ? undefined : 'Schritt hier einfügen'} onClick={onClick}>
      <span><Plus size={14} aria-hidden />{last && 'Schritt'}</span>
    </button>
  );
}
