/**
 * ►►► **Eine Uhrzeit, wie man sie tippt** – lesen (`parseClock`) und tippen (`typeClock`). ◄◄◄
 * Rein, ohne React, damit ein Wächter sie direkt prüft (`scripts/clock.test.mjs`). Die Lesart
 * ist dieselbe wie am Server (`domain/timekeeping.clock_minute`).
 */

/** «13:40», «13.40», «1340», «940», «13» (= 13:00) → Minute des Tages; sonst `null`. Die letzten
 *  zwei Ziffern sind die Minuten. */
export function parseClock(raw: string): number | null {
  // Dieselbe Lesart wie der Server (`domain/timekeeping.clock_minute`): «13:40», «13.40»,
  // «1340», «940», «13» (= 13:00) – die letzten zwei Ziffern sind die Minuten.
  const s = raw.trim().replace('.', ':');
  if (!/^\d{1,2}(:?\d{2})?$/.test(s)) return null;
  const [h, m] = s.includes(':') ? s.split(':') : s.length <= 2 ? [s, '0'] : [s.slice(0, -2), s.slice(-2)];
  return Number(h) < 24 && Number(m) < 60 ? Number(h) * 60 + Number(m) : null;
}

/**
 * **Der Doppelpunkt kommt von selbst** – beim Tippen einer Uhrzeit: nach der Stunde steht er da
 * («15» → «15:», «1508» → «15:08»; beginnt sie mit 3–9, ist die Stunde einstellig: «9» → «9:»).
 * Beim Löschen bleibt der Text, wie er ist – sonst käme der Doppelpunkt sofort zurück.
 */
export function typeClock(prev: string, next: string): string {
  if (next.length < prev.length) return next;
  const digits = next.replace(/\D/g, '').slice(0, 4);
  if (!digits) return '';
  const hourLen = Number(digits[0]) >= 3 ? 1 : 2;
  const h = digits.slice(0, hourLen);
  return h.length < hourLen ? h : `${h}:${digits.slice(hourLen, hourLen + 2)}`;
}
