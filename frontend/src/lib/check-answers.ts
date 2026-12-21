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

/** Wie viele Werte – bei einem Los die Stichprobe (dieselbe Regel wie `domain/checks.values_needed`). */
export function valuesNeeded(p: PointLike, lot: boolean): number {
  return lot && (p.form === 'yesno' || p.form === 'number') ? (p.sample ?? 1) : 1;
}

/** Die Prüfpunkte, die hier dran sind: nicht weggefallen, «wer es macht» beim Erledigen, sonst «jemand anderes». */
export function pointsFor<P extends PointLike>(step: { checks: P[] }, second: boolean): P[] {
  return step.checks.filter((p) => !p.dropped && (p.by === 'other') === second);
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
