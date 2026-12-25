/**
 * ►►► **Was vom Verlauf von Anfang an dasteht** (U97) – die fünf jüngsten Einträge, dazu Geplantes und alles, was auf eine
 * Antwort wartet, egal wie alt. ◄◄◄ Der Rest steht hinter «Ältere zeigen». Offenes ist nie verborgen. Ohne Imports, damit
 * `scripts/history-shown.test.mjs` es prüft.
 */

export const FIRST = 5;

type Row = { key: string; at: string; message?: { open?: boolean | null; planned?: boolean | null } | null };

/** Die Schlüssel, die dastehen. `open`: hier zählt, was wartet (an der Person – ein Spiegel kennt kein «offen»). */
export function shownKeys(entries: Row[], open: boolean): Set<string> {
  let n = 0;
  return new Set(entries.filter((e) => {
    if (e.message?.planned) return true;
    n += 1;
    return n <= FIRST || (open && !!e.message?.open);
  }).map((e) => e.key));
}

/** Wartet hier etwas, das älter ist als alles Geladene? Dann muss die nächste Seite her. */
export function waitsFurther(entries: Row[], tasks: { key: string; since: string }[]): boolean {
  if (!entries.length) return false;
  const oldest = Math.min(...entries.map((e) => Date.parse(e.at)));
  return tasks.some((t) => t.key.startsWith('msg:') && Date.parse(t.since) < oldest);
}
