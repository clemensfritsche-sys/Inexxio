/**
 * ►►► **Der Entwurf der nächsten Fassung eines Artikels** (Neubau E8, R9, R20). ◄◄◄
 *
 * Was im Abschnitt «Inhalt» steht – Einheit, Rückverfolgung, Sicherheit, Betriebsmittel, Reifegrad, Merkmale,
 * Zoll, das Teil in Onshape und sein STEP-Abzug – ist der Inhalt der nächsten Fassung. Die Pflichtwahlen sind
 * **ohne Vorbelegung** (`null` = noch nicht gewählt). **Geändert** heisst: anders als die jüngste Fassung
 * (`article.draft`); dieselbe Frage stellt der Server (`domain/article.same_problem`). Rein, ohne React –
 * getestet in `scripts/article-draft.test.mjs`.
 */

/** Das Teil in Onshape, wie es in der Fassung steht (`domain/article._onshape`). */
export interface OnshapeLink {
  url: string; version: string; part: string;
  document?: string; version_name?: string; part_name?: string;
}

/** Die Eingabe: Text als Text, Wahlen als Schlüssel oder `null`. */
export interface ArticleForm {
  unit: string;
  trace: string | null;
  safety: boolean | null;
  asset: boolean;
  maturity: string | null;
  /** Die Spezifikation als Merkmale – je Merkmal ein Chip. */
  spec: string[];
  hs_code: string;
  origin: string;
  /** Die Konformität (E13, R48): Richtlinien und Normen – je Zeile eine. */
  conformity: string;
  onshape: OnshapeLink | null;
  step: number | null;
}

/** Was der Artikel dazu braucht – nur die gelesenen Teile der Antwort (`Article`). */
export interface ArticleLike { draft: Record<string, unknown> }

const text = (v: unknown): string => (typeof v === 'string' ? v : typeof v === 'number' ? String(v) : '');
const choice = (v: unknown): string | null => (typeof v === 'string' && v ? v : null);

/** Die Merkmale einer Fassung – eine Liste; ein alter Text (vor dem 21.12.2026) an seinen Kommas getrennt, wie der
 *  Server ihn liest (`domain/article.tags`). */
export function tagsOf(v: unknown): string[] {
  if (Array.isArray(v)) return v.map((t) => String(t));
  return text(v).split(',').map((t) => t.trim()).filter(Boolean);
}

/** ►► **Ein Merkmal dazu** – getippt und mit Enter oder Komma bestätigt (eingefügter Text mit Kommas gibt mehrere
 *  Chips, sichtbar). Leeres und ein Merkmal, das schon dasteht (gross/klein egal), kommen nicht doppelt. ◄◄ */
export function addTags(tags: string[], typed: string): string[] {
  const out = [...tags];
  for (const raw of typed.split(',')) {
    const word = raw.trim();
    if (word && !out.some((t) => t.toLowerCase() === word.toLowerCase())) out.push(word);
  }
  return out;
}

function linkOf(v: unknown): OnshapeLink | null {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return null;
  const o = v as Record<string, unknown>;
  if (!o.url || !o.version || !o.part) return null;
  const out: OnshapeLink = { url: text(o.url), version: text(o.version), part: text(o.part) };
  for (const k of ['document', 'version_name', 'part_name'] as const) if (text(o[k])) out[k] = text(o[k]);
  return out;
}

/** Die Eingabe, wie die jüngste Fassung sie hat (ohne Fassung: alles offen) – Ausgangspunkt von «Verwerfen». */
export function formOf(a: ArticleLike): ArticleForm {
  const d = a.draft;
  return {
    unit: text(d.unit) || 'Stk',
    trace: choice(d.trace),
    safety: typeof d.safety === 'boolean' ? d.safety : null,
    asset: d.asset === true,
    maturity: choice(d.maturity),
    spec: tagsOf(d.spec),
    hs_code: text(d.hs_code),
    origin: text(d.origin),
    conformity: Array.isArray(d.conformity) ? d.conformity.map(String).join('\n') : '',
    onshape: linkOf(d.onshape),
    step: typeof d.step === 'number' ? d.step : null,
  };
}

/** Der Inhalt, der geprüft und freigegeben wird – leere Texte als `null`, wie der Server sie hält. */
export function contentOf(f: ArticleForm): Record<string, unknown> {
  return {
    unit: f.unit, trace: f.trace, safety: f.safety, asset: f.asset, maturity: f.maturity,
    spec: f.spec, hs_code: f.hs_code.trim() || null, origin: f.origin.trim().toUpperCase() || null,
    conformity: f.conformity.split('\n').map((l) => l.trim()).filter(Boolean),
    onshape: f.onshape, step: f.step,
  };
}

/** ►► **Ist etwas geändert?** – irgendein Teil anders als die jüngste Fassung. Vor der ersten Fassung gibt es
 *  nichts, das gilt (dann wird nicht gefragt). ◄◄ */
export function dirtyOf(a: ArticleLike, f: ArticleForm): boolean {
  return JSON.stringify(contentOf(formOf(a))) !== JSON.stringify(contentOf(f));
}

/** Der Wechsel zur nächsten Fassung (R20) – ab der zweiten Pflicht, ohne Vorbelegung. */
export interface ChangeForm {
  interchangeable: 'yes' | 'no' | null;
  previous: 'use_up' | 'blocked' | null;
  until: string;
  /** «Bis Auftrag … fertig ist» (E10b): die Objektnummer eines laufenden Auftrags. */
  order: number | null;
}

export const NO_CHANGE: ChangeForm = { interchangeable: null, previous: null, until: '', order: null };

/** Der Wechsel, wie ihn der Server liest: «Vorfassung», «spätestens bis» und «bis Auftrag» nur bei Ja. */
export function changeOf(c: ChangeForm): {
  interchangeable: ChangeForm['interchangeable']; previous: ChangeForm['previous']; use_up_until: string | null;
  use_up_order: number | null;
} {
  const yes = c.interchangeable === 'yes';
  const useUp = yes && c.previous === 'use_up';
  return {
    interchangeable: c.interchangeable,
    previous: yes ? c.previous : null,
    use_up_until: useUp && c.until ? c.until : null,
    use_up_order: useUp ? c.order : null,
  };
}
