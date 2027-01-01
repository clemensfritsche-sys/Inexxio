/**
 * ►►► **Der Entwurf der nächsten Fassung einer Vorlage** (R1 Punkt 1, Inhaber 20.12.2026). ◄◄◄
 *
 * Was in «Ablauf» steht – Name, Start, Verrechnung, Anteil der Anzahlung, Schritte (E10a) – ist der Entwurf der
 * nächsten Fassung.
 * **Geändert** heisst: anders als die jüngste Fassung (`template.name`, `template.draft`); nur dann zeigt
 * die Vorlage das Freigeben. Dieselbe Frage stellt der Server (`domain/template.same_problem`): eine Fassung
 * ohne Änderung weist er ab. Rein, ohne React – getestet in `scripts/template-draft.test.mjs`.
 */

import { joined } from './words';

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
  /** Die Prüfpunkte des Schritts (E11, `domain/checks`). */
  checks: CheckForm[];
  /** Womit der Schritt gemacht wird (E12, `domain/uses`): Material mit Menge, ein Betriebsmittel ohne. */
  uses: UseForm[];
}

/** Ein Eintrag «Womit» in der Eingabe: der Artikel (noch keiner = `null`) und die Menge als Text (leer = Betriebsmittel). */
export interface UseForm {
  article: number | null;
  quantity: string;
}

/** Ein Prüfpunkt in der Eingabe (`domain/checks.clean_check`): Zahlen als Text, Wahlen ohne Vorbelegung (`null`). */
export interface CheckForm {
  ask: string;
  form: string | null;
  expect: boolean | null;
  nominal: string;
  minus: string;
  plus: string;
  unit: string;
  by: string | null;
  photo_ok: boolean;
  if_bad: string | null;
  rework_max: string;
  sample: string;
  /** Nur Ja/Nein (E13, R48): fällt die Antwort so aus, verlangt der Schluss die Konformitätserklärung. */
  paper_if: boolean | null;
  /** Nur eine Zahl (E14, R55): der Zählerstand des Stücks. */
  meter: boolean;
}

/** Die Eingabe: alles als Text bzw. die gewählte Verrechnung (`null` = noch keine). */
export interface TemplateForm {
  name: string;
  /** Womit der Auftrag beginnt: `none` · `new` · `existing` · `from` (E14). */
  start: string;
  billing: string | null;
  percent: string;
  steps: StepForm[];
  /** Der Schluss (E13): wohin gute Stücke gehen (`stock` · `customer`, `null` = noch nicht gewählt) und welche Papiere. */
  good: string | null;
  papers: string[];
}

/** Ein neuer, leerer Schritt – nichts vorbelegt ausser «bei uns» (der Ort ist keine Pflichtwahl). */
export function emptyStep(): StepForm {
  return { what: '', text: '', who: [], where: 'here', sometimes: null, documents: [], checks: [], uses: [] };
}

/** Ein neuer Prüfpunkt – Form und «wer prüft» sind Pflichtwahlen ohne Vorbelegung. */
export function emptyCheck(): CheckForm {
  return { ask: '', form: null, expect: null, nominal: '', minus: '', plus: '', unit: '', by: null, photo_ok: false,
    if_bad: null, rework_max: '', sample: '', paper_if: null, meter: false };
}

const text = (v: unknown) => (typeof v === 'string' ? v : typeof v === 'number' ? String(v) : '');
const pick = (v: unknown) => (typeof v === 'string' ? v : null);

function checkOf(raw: unknown): CheckForm {
  const r = raw && typeof raw === 'object' ? raw as Record<string, unknown> : {};
  return {
    ask: text(r.ask), form: pick(r.form), expect: typeof r.expect === 'boolean' ? r.expect : null,
    nominal: text(r.nominal), minus: text(r.minus), plus: text(r.plus), unit: text(r.unit), by: pick(r.by),
    photo_ok: r.photo_ok === true, if_bad: pick(r.if_bad), rework_max: text(r.rework_max),
    sample: typeof r.sample === 'number' && r.sample > 1 ? String(r.sample) : '',
    paper_if: typeof r.paper_if === 'boolean' ? r.paper_if : null,
    meter: r.meter === true,
  };
}

/** Hat der Prüfpunkt ein Soll? (dieselbe Frage wie `domain/checks.has_soll`) – erst dann «wenn nicht gut». */
export function hasSoll(c: CheckForm): boolean {
  return (c.form === 'yesno' && c.expect !== null) || (c.form === 'number' && c.nominal.trim() !== '');
}

/** **Was an einem Prüfpunkt vom Normalfall abweicht** – die Zeile neben «Mehr»; leer = nichts. */
export function checkExtras(c: CheckForm): string {
  const n = Number(c.sample);
  return joined([
    c.by === 'other' && c.photo_ok ? 'auch am Foto' : null,
    c.form === 'number' && c.meter ? 'Zählerstand' : null,
    c.form === 'yesno' && c.paper_if !== null ? `Konformitätserklärung bei ${c.paper_if ? 'Ja' : 'Nein'}` : null,
    (c.form === 'yesno' || c.form === 'number') && n > 1 ? `${n} Stück je Los` : null,
  ]);
}

const num = (v: string) => (v.trim() ? v.trim() : null);
const whole = (v: string) => (v.trim() ? Number(v.trim()) : null);

/** ►► **Ein Prüfpunkt, wie er freigegeben wird** – nur die Teile, die es bei seiner Form gibt; alles andere
 *  bietet die Eingabe gar nicht an (der Server weist Überzähliges ab, er kürzt nie). ◄◄ */
export function checkOut(c: CheckForm): Record<string, unknown> {
  const out: Record<string, unknown> = { ask: c.ask.trim(), form: c.form, by: c.by, photo_ok: c.by === 'other' && c.photo_ok };
  if (c.form === 'yesno') {
    out.expect = c.expect;
    if (c.paper_if !== null) out.paper_if = c.paper_if;
  }
  if (c.form === 'number') {
    Object.assign(out, { nominal: num(c.nominal), minus: num(c.minus), plus: num(c.plus), unit: c.unit.trim() });
    if (c.meter) out.meter = true;
  }
  if (hasSoll(c)) {
    out.if_bad = c.if_bad;
    if (c.if_bad === 'rework') out.rework_max = whole(c.rework_max);
  }
  if (c.form === 'yesno' || c.form === 'number') out.sample = whole(c.sample) ?? 1;
  return out;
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
    checks: Array.isArray(r.checks) ? r.checks.map(checkOf) : [],
    uses: Array.isArray(r.uses) ? r.uses.map(useOf) : [],
  };
}

function useOf(raw: unknown): UseForm {
  const r = raw && typeof raw === 'object' ? raw as Record<string, unknown> : {};
  const q = r.quantity;
  return { article: typeof r.article === 'number' ? r.article : null,
    quantity: typeof q === 'string' || typeof q === 'number' ? String(q) : '' };
}

/** ►► **Ein Eintrag «Womit», wie er freigegeben wird** – leere Menge heisst Betriebsmittel (ohne Menge); ob das zum
 *  Artikel passt, sagt der Server am Feld. ◄◄ */
export function useOut(u: UseForm): Record<string, unknown> {
  const q = u.quantity.trim();
  return { article: u.article, quantity: q ? q : null };
}

/** Ein Schritt, wie er freigegeben wird – Text ohne Leerraum am Rand. */
export function stepOut(s: StepForm): Record<string, unknown> {
  return { ...s, what: s.what.trim(), text: s.text.trim(), checks: s.checks.map(checkOut), uses: s.uses.map(useOut) };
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
    ...finishOf(t.draft.finish),
  };
}

function finishOf(raw: unknown): { good: string | null; papers: string[] } {
  const r = raw && typeof raw === 'object' ? raw as Record<string, unknown> : {};
  return { good: pick(r.good), papers: Array.isArray(r.papers) ? r.papers.filter((x): x is string => typeof x === 'string') : [] };
}

/** Der Inhalt, der freigegeben wird: der Anteil nur bei der Anzahlung (sonst weist der Dienst ihn ab). */
export function contentOf(t: TemplateLike, form: TemplateForm): Record<string, unknown> {
  const content: Record<string, unknown> = {
    ...t.draft, start: { pieces: form.start }, billing: form.billing, steps: form.steps.map(stepOut),
  };
  // Der Schluss gibt es nur mit Stücken (E13): ohne Stück geht er nicht mit.
  if (form.start === 'none') delete content.finish;
  else content.finish = { good: form.good, papers: form.papers };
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
  if (form.good !== now.good || form.papers.join() !== now.papers.join()) return true;
  if (JSON.stringify(form.steps.map(stepOut)) !== JSON.stringify(now.steps.map(stepOut))) return true;
  return form.billing === 'deposit' && form.percent.trim() !== now.percent;
}

/**
 * **Welche Fassung gilt, und welche noch wartet** (T9) – die jüngste ist nicht immer die gültige: ändert sie eine
 * Prüfung, wartet sie auf eine zweite Person, und so lange laufen neue Aufträge nach der bisherigen.
 */
export function versionsText(versions: readonly { n: number; state?: string | null }[]): string {
  const valid = versions.find((v) => v.state === 'valid');
  const waiting = versions.find((v) => v.state === 'waiting');
  return [valid ? `Fassung ${valid.n} gilt.` : null,
    waiting ? `Fassung ${waiting.n} wartet auf die Bestätigung einer anderen Person mit «Konstruieren».` : null,
  ].filter(Boolean).join(' ');
}
