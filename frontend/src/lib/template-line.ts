/**
 * ►►► **Die Linie einer Vorlage** – dieselben Punkte, die ihr Auftrag zeigen wird (`lib/order-line`), aus dem Entwurf. ◄◄◄ Wie
 * verrechnet wird, sagen die Geldpunkte; was noch fehlt, steht am Punkt. Rein, ohne React – getestet in
 * `scripts/template-line.test.mjs`.
 */
import type { Point } from '@/lib/order-line';
import type { StepForm, TemplateForm } from '@/lib/template-draft';
import { TEMPLATE_WORDS, lookup } from '@/lib/vocab';

/** Was am Schritt noch Pflicht ist – dieselben Felder, die «fehlt» tragen. */
function stepGaps(s: StepForm): string[] {
  return [!s.what.trim() && 'Was', !s.who.length && 'Wer kann das?', s.sometimes === null && 'Immer oder manchmal?'].filter((x): x is string => !!x);
}

function stepFact(s: StepForm): string {
  const n = s.checks.length;
  return [s.who.join(' oder '), s.where === 'customer' ? 'beim Kunden' : s.where === 'away' ? 'auswärts' : null, s.sometimes ? 'manchmal' : null,
    n ? `${n} ${n === 1 ? 'Prüfpunkt' : 'Prüfpunkte'}` : null].filter(Boolean).join(', ');
}

/** Ein Punkt mit dem, was ihm fehlt – die Tatsache steht erst da, wenn nichts mehr fehlt. */
const point = (p: Pick<Point, 'key' | 'kind' | 'name' | 'fact'> & Partial<Point>, gaps: string[] = []): Point =>
  ({ state: 'later', aside: [], ...p, ...(gaps.length ? { fact: `Fehlt: ${gaps.join(', ')}`, loud: true } : {}) });

/** `hint`: der Hinweis des Servers zur gültigen Fassung (nach der letzten Prüfung kommt noch Arbeit) – neben dem letzten Schritt. */
export function templateLine(f: TemplateForm, hint?: string | null): Point[] {
  const out: Point[] = [];
  const percent = f.percent.trim();
  if (f.billing === 'offer' || f.billing === 'deposit') {
    out.push(point({ key: 'offer', kind: 'offer', name: 'Offerte und Ja', fact: 'die Arbeit beginnt mit dem Ja', lock: { word: 'zuerst Ja', sentence: null } }));
  }
  if (f.billing === 'deposit') {
    out.push(point({ key: 'deposit', kind: 'deposit', name: percent ? `Anzahlung ${percent} %` : 'Anzahlung', fact: 'bezahlt, bevor die Arbeit beginnt',
      lock: { word: 'zuerst bezahlt', sentence: null } }, percent ? [] : ['Anteil in Prozent']));
  }
  f.steps.forEach((s, i) => out.push(point({ key: `step:${i + 1}`, kind: 'step', n: i + 1, place: i + 1, name: s.what.trim() || 'Neuer Schritt', fact: stepFact(s) }, stepGaps(s))));
  const end = out.at(-1);
  if (hint && end?.kind === 'step') end.aside.push({ key: 'hint', open: true, title: 'Prüfung nicht zuletzt', reason: hint, who: null });
  if (f.start !== 'none') {
    const papers = f.papers.map((p) => lookup(TEMPLATE_WORDS.papers, p)).filter(Boolean).join(' und ');
    out.push(point({ key: 'out', kind: 'out', name: f.good === 'stock' ? 'Ins Lager' : f.good === 'customer' ? 'Ware hinaus' : 'Schluss',
      fact: [f.good === 'stock' ? 'gute Stücke an einen Lagerplatz' : 'zum Kunden', papers && `mit ${papers}`].filter(Boolean).join(', ') }, f.good ? [] : ['Wohin gute Stücke gehen']));
  }
  if (f.billing && f.billing !== 'none') {
    out.push(point({ key: 'invoice', kind: 'invoice', name: 'Rechnung', fact: f.billing === 'deposit' ? 'am Schluss, abzüglich der Anzahlung' : 'am Schluss' }),
      point({ key: 'paid', kind: 'paid', name: 'Bezahlt', fact: 'nach der Rechnung' }));
  }
  return out;
}
