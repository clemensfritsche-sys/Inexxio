/**
 * ►►► **Der Entwurf der nächsten Fassung einer Vorlage** (R1 Punkt 1, Inhaber 20.12.2026). ◄◄◄
 *
 * Was in «Ablauf» steht – Name, Start, Verrechnung, Anteil der Anzahlung, Schritte (E10a) – ist der Entwurf der
 * nächsten Fassung.
 * **Geändert** heisst: anders als die jüngste Fassung (`template.name`, `template.draft`); nur dann zeigt
 * die Vorlage das Freigeben. Dieselbe Frage stellt der Server (`domain/template.same_problem`): eine Fassung
 * ohne Änderung weist er ab. Rein, ohne React – getestet in `scripts/template-draft.test.mjs`.
 */

/** Was die Vorlage dazu braucht – die Form der Antwort (`Template`), nur die gelesenen Teile. */
export interface TemplateLike {
  name: string;
  draft: Record<string, unknown>;
}

/** Ein Schritt in der Eingabe (`domain/template.clean_step`): «immer oder manchmal» ohne Vorbelegung (`null`). */
export interface StepForm {
  what: string;
  text: string;
  who: string[];
  where: string;
  sometimes: boolean | null;
  documents: number[];
}

/** Die Eingabe: alles als Text bzw. die gewählte Verrechnung (`null` = noch keine). */
export interface TemplateForm {
  name: string;
  /** Womit der Auftrag beginnt: `none` · `new` · `existing`. */
  start: string;
  billing: string | null;
  percent: string;
  steps: StepForm[];
}

/** Ein neuer, leerer Schritt – nichts vorbelegt ausser «bei uns» (der Ort ist keine Pflichtwahl). */
export function emptyStep(): StepForm {
  return { what: '', text: '', who: [], where: 'here', sometimes: null, documents: [] };
}

function stepOf(raw: unknown): StepForm {
  const r = raw && typeof raw === 'object' ? raw as Record<string, unknown> : {};
  return {
    what: typeof r.what === 'string' ? r.what : '',
    text: typeof r.text === 'string' ? r.text : '',
    who: Array.isArray(r.who) ? r.who.filter((w): w is string => typeof w === 'string') : [],
    where: typeof r.where === 'string' ? r.where : 'here',
    sometimes: typeof r.sometimes === 'boolean' ? r.sometimes : null,
    documents: Array.isArray(r.documents) ? r.documents.filter((d): d is number => typeof d === 'number') : [],
  };
}

/** Ein Schritt, wie er freigegeben wird – Text ohne Leerraum am Rand. */
function stepOut(s: StepForm): StepForm {
  return { ...s, what: s.what.trim(), text: s.text.trim() };
}

/** Die Eingabe, wie die jüngste Fassung sie hat – der Ausgangspunkt und das Ziel von «Verwerfen». */
export function formOf(t: TemplateLike): TemplateForm {
  const b = t.draft.billing;
  const p = t.draft.deposit_percent;
  const start = t.draft.start && typeof t.draft.start === 'object' ? (t.draft.start as Record<string, unknown>).pieces : null;
  return {
    name: t.name, start: typeof start === 'string' ? start : 'none', billing: typeof b === 'string' ? b : null,
    percent: typeof p === 'number' ? String(p) : '',
    steps: Array.isArray(t.draft.steps) ? t.draft.steps.map(stepOf) : [],
  };
}

/** Der Inhalt, der freigegeben wird: der Anteil nur bei der Anzahlung (sonst weist der Dienst ihn ab). */
export function contentOf(t: TemplateLike, form: TemplateForm): Record<string, unknown> {
  const content: Record<string, unknown> = {
    ...t.draft, start: { pieces: form.start }, billing: form.billing, steps: form.steps.map(stepOut),
  };
  if (form.billing === 'deposit') content.deposit_percent = form.percent.trim() ? Number(form.percent) : null;
  else delete content.deposit_percent;
  return content;
}

/** ►► **Ist etwas geändert?** – Name (ohne Leerraum am Rand), Start, Verrechnung, Anteil oder Schritte anders als die jüngste
 *  Fassung. Vor der ersten Fassung gibt es nichts, das gilt: dann ist es nie «geändert» (gefragt wird dort
 *  nicht). ◄◄ */
export function dirtyOf(t: TemplateLike, form: TemplateForm): boolean {
  const now = formOf(t);
  if (form.name.trim() !== now.name.trim()) return true;
  if (form.billing !== now.billing || form.start !== now.start) return true;
  if (JSON.stringify(form.steps.map(stepOut)) !== JSON.stringify(now.steps.map(stepOut))) return true;
  return form.billing === 'deposit' && form.percent.trim() !== now.percent;
}
