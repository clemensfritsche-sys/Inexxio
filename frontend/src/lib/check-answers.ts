/**
 * ►►► **Die Antworten auf Prüfpunkte – rein** (E11, R29–R31). ◄◄◄
 *
 * Was die Eingabe am Auftrag hält (`AnswerDraft`) und was davon an den Server geht (`answersOut`): genau die Werte,
 * die der Prüfpunkt verlangt (bei einem Los die Stichprobe, `valuesNeeded` = `domain/checks.values_needed`), nichts
 * ergänzt, nichts gekürzt – was fehlt, sagt der Server mit dem Satz am Prüfpunkt. Ohne React, getestet in
 * `scripts/check-answers.test.mjs`.
 */

/** Ein Prüfpunkt, wie ihn der Auftrag zeigt (`PointOut`) – nur die gelesenen Teile. */
interface PointLike { j: number; form: string; by: string; sample?: number | null; dropped: boolean }

/** Eine Antwort in der Eingabe: Werte als Text («ja» · «nein» bei Ja/Nein), Foto, Unterschrift, Prüfmittel. */
export interface AnswerDraft {
  values: string[];
  document: number | null;
  image: string | null;
  tool: number | null;
  remote: boolean;
}

/** Eine Antwort, wie der Server sie nimmt (`AnswerIn`). */
interface AnswerOut {
  point: number; values: unknown[]; document: number | null; image: string | null; tool: number | null; remote: boolean;
}

/** Was ein «nicht gut» an diesem Prüfpunkt auslöst (`PointOut`). */
interface Judged extends PointLike {
  expect?: boolean | null; low?: string | null; high?: string | null; if_bad?: string | null; rework_max?: number | null;
}

/** Ist einer der eingetippten Werte ausserhalb des Solls? Leeres und Unlesbares urteilt der Server. */
function isBad(p: Judged, values: string[]): boolean {
  const typed = values.map((v) => (v ?? '').trim()).filter(Boolean);
  if (p.form === 'yesno') return p.expect != null && typed.some((v) => (v === 'ja') !== p.expect);
  if (p.form !== 'number' || p.low == null || p.high == null) return false;
  const [low, high] = [Number(p.low), Number(p.high)];
  return typed.map((v) => v.replace(',', '.')).filter((v) => /^-?\d+(\.\d+)?$/.test(v)).some((v) => Number(v) < low || Number(v) > high);
}

/** ►►► **Was diese Antwort auslöst – bevor sie gegeben ist** (T4, R32): ein «nicht gut» sperrt das Stück oder schickt es
 *  in die Nacharbeit; `pass` = der wievielte Durchlauf das ist (`domain/steps._left`). `null` = nichts Besonderes. ◄◄◄ */
export function consequence(p: Judged, values: string[], pass: number, unit = 'das Stück'): string | null {
  if (!isBad(p, values)) return null;
  const max = p.if_bad === 'rework' ? p.rework_max ?? 0 : 0;
  return max - (pass - 1) > 0 ? `Nicht gut – danach Nacharbeit ${pass} von ${max}.` : `Nicht gut – danach ist ${unit} gesperrt.`;
}

/** Wie viele Werte – bei einem Los die Stichprobe (dieselbe Regel wie `domain/checks.values_needed`). */
export function valuesNeeded(p: PointLike, lot: boolean): number {
  return lot && (p.form === 'yesno' || p.form === 'number') ? (p.sample ?? 1) : 1;
}

/** Die Prüfpunkte, die hier dran sind: nicht weggefallen, «wer es macht» beim Erledigen, sonst «jemand anderes». */
export function pointsFor<P extends PointLike>(step: { checks: P[] }, second: boolean): P[] {
  return step.checks.filter((p) => !p.dropped && (p.by === 'other') === second);
}

/** ►► **Was an den Prüfpunkten noch fehlt** (U59) – je Prüfpunkt ein Wort, in ihrer Reihe; leer = es kann losgehen.
 *  Nur, was ganz leer ist (`domain/checks.clean_values`, `checking._answer`); ob ein Wert stimmt, urteilt der Server. ◄◄ */
export function missingAnswers(points: (PointLike & { ask: string })[], drafts: Record<number, AnswerDraft>, lot: boolean): string[] {
  return points.flatMap((p) => {
    const d = drafts[p.j];
    if (p.form === 'photo') return d?.document == null ? [`Foto zu «${p.ask}»`] : [];
    const need = valuesNeeded(p, lot);
    const empty = Array.from({ length: need }, (_, i) => d?.values[i]?.trim()).filter((v) => !v).length;
    if (empty) return [need > 1 ? `«${p.ask}», ${empty} von ${need} Werten` : `«${p.ask}»`];
    return p.form === 'signature' && !d?.image ? [`Unterschrift zu «${p.ask}»`] : [];
  });
}

/** ►► **Die Antworten, wie der Server sie nimmt** – je Prüfpunkt genau so viele Werte wie verlangt (ein leerer
 *  bleibt leer bzw. `null` bei Ja/Nein – der Server weist ab), ein Foto ohne Wert, das Bild nur bei der Unterschrift. ◄◄ */
export function answersOut(points: PointLike[], drafts: Record<number, AnswerDraft>, lot: boolean): AnswerOut[] {
  return points.map((p) => {
    const d = drafts[p.j] ?? { values: [], document: null, image: null, tool: null, remote: false };
    const need = p.form === 'photo' ? 0 : valuesNeeded(p, lot);
    const raw = Array.from({ length: need }, (_, i) => (d.values[i] ?? '').trim());
    const values = p.form === 'yesno' ? raw.map((v) => (v === 'ja' ? true : v === 'nein' ? false : null)) : raw;
    return { point: p.j, values, document: d.document, image: p.form === 'signature' ? d.image : null, tool: d.tool,
      remote: d.remote };
  });
}
