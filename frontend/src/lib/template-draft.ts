/**
 * ►►► **Der Entwurf der nächsten Fassung einer Vorlage** (R1 Punkt 1, Inhaber 20.12.2026). ◄◄◄
 *
 * Was in «Ablauf» steht – Name, Verrechnung, Anteil der Anzahlung – ist der Entwurf der nächsten Fassung.
 * **Geändert** heisst: anders als die jüngste Fassung (`template.name`, `template.draft`); nur dann zeigt
 * die Vorlage das Freigeben. Dieselbe Frage stellt der Server (`domain/template.same_problem`): eine Fassung
 * ohne Änderung weist er ab. Rein, ohne React – getestet in `scripts/template-draft.test.mjs`.
 */

/** Was die Vorlage dazu braucht – die Form der Antwort (`Template`), nur die gelesenen Teile. */
export interface TemplateLike {
  name: string;
  draft: Record<string, unknown>;
}

/** Die Eingabe: alles als Text bzw. die gewählte Verrechnung (`null` = noch keine). */
export interface TemplateForm {
  name: string;
  billing: string | null;
  percent: string;
}

/** Die Eingabe, wie die jüngste Fassung sie hat – der Ausgangspunkt und das Ziel von «Verwerfen». */
export function formOf(t: TemplateLike): TemplateForm {
  const b = t.draft.billing;
  const p = t.draft.deposit_percent;
  return { name: t.name, billing: typeof b === 'string' ? b : null, percent: typeof p === 'number' ? String(p) : '' };
}

/** Der Inhalt, der freigegeben wird: der Anteil nur bei der Anzahlung (sonst weist der Dienst ihn ab). */
export function contentOf(t: TemplateLike, form: TemplateForm): Record<string, unknown> {
  const content: Record<string, unknown> = { ...t.draft, billing: form.billing };
  if (form.billing === 'deposit') content.deposit_percent = form.percent.trim() ? Number(form.percent) : null;
  else delete content.deposit_percent;
  return content;
}

/** ►► **Ist etwas geändert?** – Name (ohne Leerraum am Rand), Verrechnung oder Anteil anders als die jüngste
 *  Fassung. Vor der ersten Fassung gibt es nichts, das gilt: dann ist es nie «geändert» (gefragt wird dort
 *  nicht). ◄◄ */
export function dirtyOf(t: TemplateLike, form: TemplateForm): boolean {
  const now = formOf(t);
  if (form.name.trim() !== now.name.trim()) return true;
  if (form.billing !== now.billing) return true;
  return form.billing === 'deposit' && form.percent.trim() !== now.percent;
}
