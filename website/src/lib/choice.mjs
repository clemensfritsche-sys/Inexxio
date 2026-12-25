// @ts-check
/**
 * ►►► **Welches Bild, welche Spanne** – die Regeln des Konfigurators, rein (`scripts/products.ts` hängt sie an die Seite). ◄◄◄
 *
 * @typedef {Record<string, string>} Answers  Frage → Antwort; `unsure` = «Weiss ich nicht»
 * @typedef {{ when: Record<string, string>, asks?: string }} Picture  `asks` = auch die Ansicht dieser Frage, solange sie offen ist
 * @typedef {{ low: number, high: number }} Span
 * @typedef {{ id: string, options: { id: string, place?: string, custom?: boolean }[] }} Question
 */
export const UNSURE = 'unsure';

/** Trifft die Bedingung zu? «*» = irgendeine Antwort. */
const met = (/** @type {Record<string, string>} */ when, /** @type {Answers} */ answers) =>
  Object.entries(when).every(([q, is]) => (is === '*' ? !!answers[q] : answers[q] === is));

/**
 * Das Bild zur Frage, die gerade gilt (`active`): zuerst eines, das von ihr handelt, davon das genaueste; hat sie keines,
 * das der nächsten Frage davor; sonst das Anfangsbild.
 * @param {Picture[]} pictures @param {string[]} order Fragen in der Reihenfolge der Seite
 * @param {Answers} answers @param {string} active
 */
export function pictureOf(pictures, order, answers, active) {
  const here = Math.max(0, order.indexOf(active));
  const rank = (/** @type {Picture} */ p) => {
    const asks = Object.keys(p.when);
    if (!asks.length) return -1000;
    const last = Math.max(...asks.map((q) => order.indexOf(q)));
    const near = asks.includes(active) ? 0 : last < here ? last - here : -100 - last;
    // Bilder, die mehrere Antworten zusammen zeigen, gehen vor – sie verlieren keine.
    return near + (asks.length - 1) * 200;
  };
  let best = 0, score = -Infinity;
  const open = !answers[active] || answers[active] === UNSURE;
  pictures.forEach((p, i) => {
    const view = open && !!active && p.asks === active;
    if (!view && !met(p.when, answers)) return;
    const r = rank(p);
    if (r > score) { best = i; score = r; }
  });
  return best;
}

/**
 * Die Spanne zur Wahl – oder `null` (kein Betrag: nach Mass, oder im ERP nicht gepflegt). Ohne gewähltes Produkt gilt die
 * weite Spanne über alle, aber nur, wenn jedes eine trägt: sonst verspräche die Seite zu wenig.
 * @param {Question[]} questions @param {Answers} answers @param {Record<string, Span>} prices
 * @returns {Span | null}
 */
export function spanOf(questions, answers, prices) {
  if (isCustom(questions, answers)) return null;
  const picked = questions.flatMap((q) => q.options.filter((o) => o.place && answers[q.id] === o.id));
  const places = (picked.length ? picked : questions.flatMap((q) => q.options.filter((o) => o.place))).map((o) => prices[o.place ?? '']);
  if (!places.length || places.some((p) => !p)) return null;
  return { low: Math.min(...places.map((p) => p.low)), high: Math.max(...places.map((p) => p.high)) };
}

/** Eine Antwort, die ganz nach Mass heisst? @param {Question[]} questions @param {Answers} answers */
export const isCustom = (questions, answers) =>
  questions.some((q) => q.options.some((o) => o.custom && answers[q.id] === o.id));

/** «41000» → «41'000», auf ganze Franken. @param {number} n */
export const francs = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, "'");
