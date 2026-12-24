// @ts-check
/**
 * Öffnungszeiten als Text – EINE Stelle für den Build (ContactPanel) und den Browser (scripts/contact.ts).
 * Gleiche Tage stehen auf einer Zeile: «Mo–Do 07:30–12:00, 13:00–17:00» · «Fr 07:30–12:00».
 * @param {{ days: number[], opens: string, closes: string }[]} spans  Wochentage 1 = Montag … 7 = Sonntag
 * @param {string[]} names  die sieben Wochentage in der Sprache der Seite, Montag zuerst
 * @returns {string[]}
 */
export function hourLines(spans, names) {
  /** @type {Map<string, string[]>} */
  const byDays = new Map();
  for (const { days, opens, closes } of spans) {
    if (!days.length) continue;
    const first = names[days[0] - 1];
    const last = names[days[days.length - 1] - 1];
    const label = first === last ? first : `${first}–${last}`;
    byDays.set(label, [...(byDays.get(label) ?? []), `${opens}–${closes}`]);
  }
  return [...byDays].map(([label, times]) => `${label} ${times.join(', ')}`);
}
