/**
 * ►►► **Gestempelt oder nicht – nie «vielleicht».** ◄◄◄
 *
 * Ein Wisch wird nicht von selbst wiederholt (Inhaber 23.12.2026, U66). Bleibt die Antwort aus, sagt nur der Server, was gilt: die Ansicht
 * wird neu gelesen, und dort steht der Stempel – oder er steht nicht dort. Lässt sie sich auch nicht lesen, ist
 * nichts bestätigt, und genau das steht da. (Kommt der erste Wisch doch noch an, schreibt der zweite nichts: der
 * Server kennt die Richtung, die schon gilt – `time_entries.swipe`.)
 */
export type Direction = 'in' | 'out';

/** So lange wartet ein Wisch auf seine Antwort – ein kalter Server braucht einige Sekunden. */
export const SWIPE_WAIT = 20_000;

/** Was die neu gelesene Ansicht sagt – mehr braucht es nicht. */
interface Seen { present_since?: string | null; last_out?: string | null }

export const NOT_STAMPED = 'Nicht gestempelt – bitte erneut wischen.';
export const UNKNOWN = 'Keine Verbindung – nicht bestätigt. Bitte erneut wischen, sobald das Netz da ist: doppelt gestempelt wird nie.';

const UNSEEN = 'Nicht bestätigt – bitte am gestrigen Tag nachsehen, ob «Gehen» eingetragen ist.';

/** Gilt der Wisch? `ok` und der Satz dazu; `seen` ist `null`, wenn sich die Ansicht nicht lesen liess. */
export function swipeTruth(direction: Direction, seen: Seen | null): { ok: boolean; text: string } {
  if (!seen) return { ok: false, text: UNKNOWN };
  const there = !!seen.present_since;
  if (there !== (direction === 'in')) return { ok: false, text: NOT_STAMPED };
  // «Gehen» ohne Uhrzeit: um Mitternacht zeigt die Ansicht schon den neuen Tag und sagt nichts über den alten.
  if (direction === 'out' && !seen.last_out) return { ok: false, text: UNSEEN };
  const at = direction === 'in' ? seen.present_since : seen.last_out;
  return { ok: true, text: `${direction === 'in' ? 'Kommen' : 'Gehen'} gestempelt${at ? ` um ${at}` : ''}.` };
}
