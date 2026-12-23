import { addDays, dayShort } from '@/lib/when';

/**
 * ►►► **Was kommt und was geht, Woche für Woche** – die offenen Rechnungen nach ihrer Fälligkeit (`company-overview`). ◄◄◄
 * Was der Server überfällig nennt, steht für sich vorn; dann die nächsten `WEEKS` × 7 Tage, der Rest unter «später». Nur eine
 * Währung – zusammengezählt wird nie über Währungen hinweg.
 */
export const WEEKS = 5;

export interface Due { due: string; overdue: boolean; open: string; currency: string }
export interface Week { key: string; label: string; over: boolean; in: number; out: number }

const daysTo = (from: string, to: string) => Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000);

export function moneyWeeks(comes: Due[], goes: Due[], currency: string, today: string): Week[] {
  const out: Week[] = [{ key: 'over', label: 'über\u00ADfällig', over: true, in: 0, out: 0 }];
  for (let i = 0; i < WEEKS; i++) {
    out.push({ key: `w${i}`, label: `bis ${dayShort(addDays(today, i * 7 + 6))}`, over: false, in: 0, out: 0 });
  }
  out.push({ key: 'later', label: 'später', over: false, in: 0, out: 0 });
  const put = (rows: Due[], side: 'in' | 'out') => rows.filter((r) => r.currency === currency).forEach((r) => {
    const n = Math.max(0, Math.floor(daysTo(today, r.due) / 7));
    out[r.overdue ? 0 : Math.min(n, WEEKS) + 1][side] += Number(r.open);
  });
  put(comes, 'in'); put(goes, 'out');
  return out;
}

/** So viele Tage sind es noch bis zu einem Tag – negativ: er ist vorbei. */
export const daysLeft = daysTo;
