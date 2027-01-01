'use client';

import { useState } from 'react';
import { Plus, X } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction, fieldOf } from '@/lib/use-action';
import { emptyStep, hasSoll, stepOut } from '@/lib/template-draft';
import { Field } from '@/components/form/field';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { StepEditor } from '@/components/erp/template/template-steps';
import { useRefused } from '@/components/erp/template/template-flow';
import type { OrderSteps } from '@/types';
import { MoneyAsk } from './order-deviations';

/**
 * ►►► **«Schritt dazu, nur hier»** (R86) ◄◄◄ – derselbe Editor wie an der Vorlage, dazu «Warum?». Die Vorlage ändert sich nicht, der
 * nächste Auftrag hat ihn nicht. Ob er hier noch geht, sagt der Server; «Kostet es etwas?» fragt es nur, solange das jemand
 * beantworten kann (`may_charge`). `onDone` nennt den neuen Schritt.
 */
export function AddStep({ order, after, data, onDone }: { order: number; after: number; data: OrderSteps; onDone: (added?: number) => void }) {
  const [step, setStep] = useState(emptyStep);
  const [reason, setReason] = useState('');
  const [money, setMoney] = useState<boolean | null>(null);
  const { refused, setRefused } = useRefused();
  const act = useAction('Nicht eingefügt.');
  const asks = data.may_charge;
  const hint = step.checks.some(hasSoll) ? null : data.places.find((p) => p.after === after)?.hint;
  return (
    <li className="erp-pt" data-kind="step" data-state="now">
      <div className="erp-pt-box">
        <div className="erp-pt-body is-form">
          <Quiet>Der Schritt gilt nur in diesem Auftrag. Die Vorlage bleibt, wie sie ist.</Quiet>
          <StepEditor at="step" step={step} may error={refused} onChange={setStep} />
          <Field name="reason" label="Warum?" value={reason} onChange={setReason} maxLength={2000} rows={2} required
            error={refused.field === 'reason' ? refused.msg : null} />
          {asks && <MoneyAsk value={money} onChange={setMoney} />}
          {hint && <Quiet>{hint}</Quiet>}
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}><Steady>
            <ActionButton icon={Plus} label="Einfügen" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim() || (asks && money === null)}
              onClick={() => void act.run(async () => {
                setRefused({ field: null, msg: null });
                const now = await api.addStep(order, { after, step: stepOut(step), reason: reason.trim(), money: asks && money === true });
                // Jeder Schritt dazu erhält die nächste Nummer: der neue ist der mit der grössten.
                onDone(Math.max(...now.steps.map((s) => s.n)));
              }, (e) => setRefused({ field: fieldOf(e), msg: e instanceof Error ? e.message : null }))} />
            <ActionButton icon={X} label="Schliessen" worded height={ACT_H.main} disabled={act.busy} onClick={() => onDone()} />
          </Steady></div>
          {/* Was ein Feld betrifft, steht dort – die Seite geht hin. */}
          {act.error && !/^(reason|step\.)/.test(refused.field ?? '') && <ErrorText msg={act.error} />}
        </div>
      </div>
    </li>
  );
}
