'use client';

import { useId } from 'react';
import { ArrowDown, ArrowUp, Check, ChevronDown, ListOrdered, Package, PackageMinus, PackageOpen, PackagePlus, Plus, Trash2, type LucideIcon } from 'lucide-react';
import { CHECK_WORDS, COMPETENCES, TEMPLATE_WORDS } from '@/lib/vocab';
import { Label } from '@/components/erp/controls';
import { Card, useFold } from '@/components/erp/detail-frame';
import { Field } from '@/components/form/field';
import { ErrorText } from '@/components/erp/hints';
import { DocumentsEditor } from './template-documents';
import { UsesEditor } from './template-uses';
import { checkExtras, emptyCheck, emptyStep, hasSoll, type CheckForm, type StepForm } from '@/lib/template-draft';

type Pieces = keyof typeof TEMPLATE_WORDS.pieces;
type Where = keyof typeof TEMPLATE_WORDS.where;

const PIECES_ORDER: Pieces[] = ['none', 'existing', 'new', 'from'];
const PIECES_ICONS: Record<Pieces, LucideIcon> = { none: Package, existing: PackageOpen, new: PackagePlus, from: PackageMinus };
const PIECES_TIP: Record<Pieces, string> = {
  none: 'Ohne Stück: Arbeit an etwas, das wir nicht führen – etwa Service beim Kunden an seiner Anlage. Je Schritt ein Tipp am Auftrag.',
  existing: 'Vorhandene Stücke: Reparatur oder Umbau an etwas, das schon da ist. Am Auftrag greift man die Stücke (Nummer oder Scan); je Stück läuft jeder Schritt.',
  new: 'Neue Stücke: Fertigung – beim Anlegen entstehen die Stücke am gewählten Artikel («im Auftrag entstanden»); je Stück läuft jeder Schritt.',
  from: 'Aus einem Stück: Ausbau – am Auftrag nennt man das Gerät und was herauskommt. Ein ganzes Stück behält seine Nummer; je Stück läuft jeder Schritt (prüfen, einlagern).',
};
const WHERE_ORDER: Where[] = ['here', 'customer', 'away'];

/** **Start** – womit der Auftrag beginnt (R25): drei Knöpfe, keine Auswahlliste. */
export function StartChoice({ value, onChange, may }: { value: string; onChange: (v: string) => void; may: boolean }) {
  return (
    <div>
      <Label>Start</Label>
      <div className="erp-choice is-four" role="group" aria-label="Start">
        {PIECES_ORDER.map((k) => {
          const Icon = PIECES_ICONS[k];
          return (
            <button key={k} type="button" className="erp-choice-tile" aria-pressed={value === k} disabled={!may}
              onClick={() => onChange(k)} data-tip={PIECES_TIP[k]}>
              <Icon size={20} aria-hidden /> {TEMPLATE_WORDS.pieces[k]}
            </button>
          );
        })}
      </div>
    </div>
  );
}

const GOOD_ORDER = ['stock', 'customer'] as const;
const GOOD_TIP: Record<(typeof GOOD_ORDER)[number], string> = {
  stock: 'Ins Lager: gute Stücke gehen an einen Lagerplatz der Gesellschaft – etwa Fertigung auf Lager.',
  customer: 'Zum Kunden: gute Stücke gehen an den Kunden; geliefert ist, was abgeschlossen ist (Lieferschein).',
};
const PAPER_ORDER = ['protocol', 'conformity'] as const;

/** **Schluss** (E13, R41, R48) – wohin gute Stücke gehen (Pflichtwahl ohne Vorbelegung) und welche Papiere der Kunde
 *  bekommt; nur mit Stücken. */
export function FinishChoice({ good, papers, onChange, may, start, error }: {
  good: string | null; papers: string[]; start: string; may: boolean; error?: string | null;
  onChange: (good: string | null, papers: string[]) => void;
}) {
  if (start === 'none') return null;
  const toggle = (p: string) => onChange(good, papers.includes(p) ? papers.filter((x) => x !== p) : [...papers, p]);
  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <Label missing={!good}>Schluss</Label>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        {GOOD_ORDER.map((k) => <Pick key={k} on={good === k} label={TEMPLATE_WORDS.good[k]} may={may}
          onClick={() => onChange(k, papers)} tip={GOOD_TIP[k]} />)}
      </div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>Papiere</span>
        {PAPER_ORDER.map((k) => <Pick key={k} on={papers.includes(k)} label={TEMPLATE_WORDS.papers[k]} may={may}
          onClick={() => toggle(k)}
          tip={k === 'conformity' ? 'Je Stück, unterschrieben von der bevollmächtigten Person – die Mappe dazu steht am Stück («Konformität»).'
            : 'Ein Protokoll der Prüfpunkte je Stück – erstellt, wenn jedes Stück durch ist.'} />)}
      </div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Kleine Wahl als Knöpfe (Ort, immer · manchmal, Fähigkeiten). */
function Pick({ on, label, onClick, may, tip }: { on: boolean; label: string; onClick: () => void; may: boolean; tip?: string }) {
  return (
    <button type="button" className="erp-pick" aria-pressed={on} disabled={!may} onClick={onClick} data-tip={tip}>
      {on && <Check size={12} aria-hidden />}{label}
    </button>
  );
}

/** Ein Schritt: Was · Anleitung · Wer kann das? · Wo · Immer oder manchmal – je Feld der Satz des Servers. */
function StepEditor({ i, step, count, may, onChange, onMove, onRemove, error }: {
  i: number; step: StepForm; count: number; may: boolean; onChange: (s: StepForm) => void;
  onMove: (to: number) => void; onRemove: () => void; error: { field: string | null; msg: string | null };
}) {
  const at = `content.steps.${i}`;
  const msg = (f: string) => (error.field === `${at}.${f}` ? error.msg : null);
  const toggle = (c: string) => onChange({
    ...step, who: COMPETENCES.filter((x) => (x === c ? !step.who.includes(x) : step.who.includes(x))),
  });
  return (
    <div className="erp-tstep" data-where-step={i + 1} data-field={at}>
      <div className="erp-tstep-h">
        <span className="erp-ic ix-tnum" aria-hidden>{i + 1}</span>
        <Field name={`${at}.what`} label="Was" value={step.what} onChange={(what) => onChange({ ...step, what })}
          maxLength={120} required readOnly={!may} error={msg('what')}
          info="Ein Verb und was – so heisst der Knopf «‹Schritt› erledigen» in der Halle, z. B. «Demontieren»." />
        {may && (
          <div style={{ display: 'flex', gap: 4 }}>
            <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Nach oben" disabled={i === 0} onClick={() => onMove(i - 1)}><ArrowUp size={14} /></button>
            <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Nach unten" disabled={i === count - 1} onClick={() => onMove(i + 1)}><ArrowDown size={14} /></button>
            <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Schritt entfernen" onClick={onRemove}><Trash2 size={14} /></button>
          </div>
        )}
      </div>
      <div className="erp-tstep-how">
        <Field name={`${at}.text`} label="Anleitung" value={step.text} onChange={(text) => onChange({ ...step, text })}
          rows={2} maxLength={4000} readOnly={!may} error={msg('text')} />
        <div>
          <Label missing={step.who.length === 0}>Wer kann das?</Label>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {COMPETENCES.map((c) => <Pick key={c} on={step.who.includes(c)} label={c} may={may} onClick={() => toggle(c)} />)}
          </div>
          {msg('who') && <ErrorText msg={msg('who')!} />}
        </div>
        <div style={{ display: 'flex', gap: '16px 24px', flexWrap: 'wrap' }}>
          <div>
            <Label>Wo</Label>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {WHERE_ORDER.map((w) => <Pick key={w} on={step.where === w} label={TEMPLATE_WORDS.where[w]} may={may}
                onClick={() => onChange({ ...step, where: w })} />)}
            </div>
          </div>
          <div>
            <Label missing={step.sometimes === null}>Immer oder manchmal?</Label>
            <div style={{ display: 'flex', gap: 6 }}>
              <Pick on={step.sometimes === false} label={TEMPLATE_WORDS.sometimes.false} may={may}
                onClick={() => onChange({ ...step, sometimes: false })} tip="Jedes Stück durchläuft diesen Schritt." />
              <Pick on={step.sometimes === true} label={TEMPLATE_WORDS.sometimes.true} may={may}
                onClick={() => onChange({ ...step, sometimes: true })} tip="In der Halle gibt es «Nicht nötig» mit Grund." />
            </div>
            {msg('sometimes') && <ErrorText msg={msg('sometimes')!} />}
          </div>
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 16, alignContent: 'start' }}>
        <DocumentsEditor at={at} documents={step.documents} may={may} error={msg('documents')}
          onChange={(documents) => onChange({ ...step, documents })} />
        <UsesEditor at={at} uses={step.uses} may={may} error={error} onChange={(uses) => onChange({ ...step, uses })} />
      </div>
      <ChecksEditor at={at} checks={step.checks} may={may} error={error}
        onChange={(checks) => onChange({ ...step, checks })} />
    </div>
  );
}

type Msg = (f: string) => string | null;

/** **Die Prüfpunkte eines Schritts** (E11, R29–R35): Frage, Form, Soll, wer prüft, wenn nicht gut, Werte am Los. */
function ChecksEditor({ at, checks, may, error, onChange }: {
  at: string; checks: CheckForm[]; may: boolean; error: { field: string | null; msg: string | null };
  onChange: (c: CheckForm[]) => void;
}) {
  if (!may && !checks.length) return null;
  return (
    <div className={checks.length ? 'erp-tstep-checks is-full' : 'erp-tstep-checks'}>
      <Label>Prüfpunkte</Label>
      {checks.map((c, j) => {
        const base = `${at}.checks.${j}`;
        const msg: Msg = (f) => (error.field === `${base}.${f}` || (f === '' && error.field === base) ? error.msg : null);
        return (
          <CheckEditor key={j} c={c} base={base} may={may} msg={msg}
            onChange={(x) => onChange(checks.map((y, k) => (k === j ? x : y)))}
            onRemove={() => onChange(checks.filter((_, k) => k !== j))} />
        );
      })}
      {may && (
        <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ justifySelf: 'start' }}
          onClick={() => onChange([...checks, emptyCheck()])}>
          <Plus size={14} aria-hidden /> Prüfpunkt
        </button>
      )}
    </div>
  );
}

const FORM_ORDER = Object.keys(CHECK_WORDS.form) as (keyof typeof CHECK_WORDS.form)[];
const BY_ORDER = Object.keys(CHECK_WORDS.by) as (keyof typeof CHECK_WORDS.by)[];
const BAD_ORDER = Object.keys(CHECK_WORDS.if_bad) as (keyof typeof CHECK_WORDS.if_bad)[];

function CheckEditor({ c, base, may, msg, onChange, onRemove }: {
  c: CheckForm; base: string; may: boolean; msg: Msg; onChange: (c: CheckForm) => void; onRemove: () => void;
}) {
  const set = (part: Partial<CheckForm>) => onChange({ ...c, ...part });
  const err = msg('form') ?? msg('by') ?? msg('expect') ?? msg('if_bad') ?? msg('photo_ok') ?? msg('');
  return (
    <div className="erp-box" data-field={base}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end' }}>
        <div style={{ flex: 1 }}>
          <Field name={`${base}.ask`} label="Frage" value={c.ask} onChange={(ask) => set({ ask })} maxLength={120}
            required readOnly={!may} error={msg('ask')} placeholder="Naht i. O.?" />
        </div>
        {may && <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Prüfpunkt entfernen"
          onClick={onRemove} style={{ marginBottom: 4 }}><Trash2 size={14} /></button>}
      </div>
      <Row label="Antwort" missing={!c.form}>
        {FORM_ORDER.map((f) => <Pick key={f} on={c.form === f} label={CHECK_WORDS.form[f]} may={may}
          onClick={() => set({ form: f, expect: null, nominal: '', minus: '', plus: '', unit: '', if_bad: null, sample: '', paper_if: null, meter: false })} />)}
      </Row>
      {c.form === 'yesno' && (
        <Row label="Gut ist">
          <Pick on={c.expect === true} label="Ja" may={may} onClick={() => set({ expect: c.expect === true ? null : true })} />
          <Pick on={c.expect === false} label="Nein" may={may} onClick={() => set({ expect: c.expect === false ? null : false })}
            tip="Ohne Wahl wird nur festgehalten, nie «nicht gut»." />
        </Row>
      )}
      {c.form === 'number' && <NumberSoll c={c} base={base} may={may} msg={msg} set={set} />}
      <Row label="Wer prüft?" missing={!c.by}>
        {BY_ORDER.map((b) => <Pick key={b} on={c.by === b} label={CHECK_WORDS.by[b]} may={may}
          onClick={() => set({ by: b, photo_ok: b === 'other' && c.photo_ok })}
          tip={b === 'other' ? 'Eine zweite Person mit einer Fähigkeit des Schritts. Wer es gemacht oder mitgemacht hat, prüft allein nur mit Grund.' : undefined} />)}
      </Row>
      {hasSoll(c) && (
        <Row label="Wenn nicht gut" missing={!c.if_bad}>
          {BAD_ORDER.map((b) => <Pick key={b} on={c.if_bad === b} label={CHECK_WORDS.if_bad[b]} may={may}
            onClick={() => set({ if_bad: b, rework_max: b === 'rework' ? c.rework_max : '' })} />)}
        </Row>
      )}
      {hasSoll(c) && c.if_bad === 'rework' && (
        <div style={{ width: 200, maxWidth: '100%' }}>
          <Field name={`${base}.rework_max`} label="Höchstens so oft" value={c.rework_max}
            onChange={(rework_max) => set({ rework_max })} readOnly={!may} error={msg('rework_max')} required
            info="Danach ist das Stück gesperrt." />
        </div>
      )}
      <CheckMore c={c} base={base} may={may} msg={msg} set={set} />
      {err && <ErrorText msg={err} />}
    </div>
  );
}

/**
 * **«Mehr»** – was fast nie gilt (Foto statt vor Ort, Zählerstand, Stichprobe am Los, Konformitätserklärung): zu, mit
 * einer Zeile, was hier vom Normalfall abweicht. Eine Abweisung darin öffnet es (`data-fold`, `lib/jump`). Was Pflicht
 * ist, steht nie hier.
 */
function CheckMore({ c, base, may, msg, set }: {
  c: CheckForm; base: string; may: boolean; msg: Msg; set: (p: Partial<CheckForm>) => void;
}) {
  const { ref, open, toggle } = useFold<HTMLDivElement>(false);
  const body = useId();
  if (c.form !== 'yesno' && c.form !== 'number' && c.by !== 'other') return null;
  const said = checkExtras(c);
  if (!may && !said) return null;
  return (
    <div ref={ref} data-fold={open ? 'open' : 'closed'}>
      <button type="button" className="erp-more" aria-expanded={open} aria-controls={body} onClick={toggle}>
        <ChevronDown size={14} aria-hidden className="erp-fold-chev" /> Mehr{said && <span>{said}</span>}
      </button>
      <div id={body} hidden={!open}>
        <div style={{ display: 'grid', gap: 8, paddingTop: 8 }}>
          {c.by === 'other' && (
            <Row label="Die zweite Person prüft">
              <Pick on={!c.photo_ok} label="Vor Ort" may={may} onClick={() => set({ photo_ok: false })} />
              <Pick on={c.photo_ok} label="Auch am Foto" may={may} onClick={() => set({ photo_ok: true })}
                tip="Bei sicherheitsrelevanten Artikeln nie." />
            </Row>
          )}
          {c.form === 'number' && (
            <Row label="Die Zahl ist">
              <Pick on={!c.meter} label="Ein Messwert" may={may} onClick={() => set({ meter: false })} />
              <Pick on={c.meter} label="Der Zählerstand" may={may} onClick={() => set({ meter: true })}
                tip="Betriebsstunden oder Kilometer des Stücks – daraus schlägt das ERP die nächste Prüfung vor." />
            </Row>
          )}
          {c.form === 'yesno' && (
            <Row label="Konformitätserklärung nur, wenn die Antwort … ist">
              <Pick on={c.paper_if === true} label="Ja" may={may} onClick={() => set({ paper_if: c.paper_if === true ? null : true })}
                tip="Fällt die Antwort so aus, verlangt der Schluss die unterschriebene Konformitätserklärung des Stücks." />
              <Pick on={c.paper_if === false} label="Nein" may={may} onClick={() => set({ paper_if: c.paper_if === false ? null : false })} />
            </Row>
          )}
          {(c.form === 'yesno' || c.form === 'number') && (
            <div style={{ width: 280, maxWidth: '100%' }}>
              <Field name={`${base}.sample`} label="Wie viele Stück eines Loses messen" value={c.sample} placeholder="1"
                onChange={(sample) => set({ sample })} readOnly={!may} error={msg('sample')}
                info="Die Stichprobe an einem Los. Ist eines nicht gut, ist der Prüfpunkt nicht gut." />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function NumberSoll({ c, base, may, msg, set }: {
  c: CheckForm; base: string; may: boolean; msg: Msg; set: (p: Partial<CheckForm>) => void;
}) {
  const cell = (key: 'nominal' | 'minus' | 'plus' | 'unit', label: string, info?: string) => (
    <div>
      <Field name={`${base}.${key}`} label={label} value={c[key]} onChange={(v) => set({ [key]: v })}
        readOnly={!may} error={msg(key)} info={info} required={key === 'unit'}
        maxLength={key === 'unit' ? 20 : 30} />
    </div>
  );
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 120px), 1fr))', gap: '16px 8px', maxWidth: 520 }}>
      {cell('nominal', 'Soll', 'Ohne Soll wird nur festgehalten, nie «nicht gut».')}
      {cell('minus', 'Toleranz −')}
      {cell('plus', 'Toleranz +')}
      {cell('unit', 'Einheit')}
    </div>
  );
}

function Row({ label, missing, children }: { label: string; missing?: boolean; children: React.ReactNode }) {
  return (
    <div>
      <Label missing={missing}>{label}</Label>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'flex-end' }}>{children}</div>
    </div>
  );
}

/**
 * ►►► **Die Schritte einer Vorlage** (Zielbild 5.2, R28; E10a) – der Reihe nach, je Schritt Was, Anleitung,
 * Fähigkeiten (eine genügt), Ort und «immer oder manchmal» (Pflicht, ohne Vorbelegung). Die Prüfung macht der
 * Server beim Freigeben (T1); sein Satz steht am Feld (`content.steps.{i}.…`). ◄◄◄
 */
export function TemplateSteps({ steps, onChange, may, error }: {
  steps: StepForm[]; onChange: (s: StepForm[]) => void; may: boolean;
  error: { field: string | null; msg: string | null };
}) {
  const set = (i: number, s: StepForm) => onChange(steps.map((x, j) => (j === i ? s : x)));
  const move = (from: number, to: number) => {
    const next = [...steps];
    const [s] = next.splice(from, 1);
    next.splice(to, 0, s);
    onChange(next);
  };
  return (
    <Card title="Schritte" icon={ListOrdered} jump anchor="schritte" dashed={!steps.length}
      info="Der Reihe nach – sie gelten erst mit der nächsten Fassung.">
      {steps.length === 0 && <span className="erp-lab">Ohne Schritte läuft ein Auftrag von Start bis Schluss.</span>}
      {steps.map((s, i) => (
        <StepEditor key={i} i={i} step={s} count={steps.length} may={may} onChange={(x) => set(i, x)}
          onMove={(to) => move(i, to)} onRemove={() => onChange(steps.filter((_, j) => j !== i))} error={error} />
      ))}
      {may && (
        <button type="button" className="kt-add" style={{ justifySelf: steps.length ? 'start' : 'center' }} onClick={() => onChange([...steps, emptyStep()])}>
          <Plus size={16} aria-hidden /> Schritt
        </button>
      )}
    </Card>
  );
}
