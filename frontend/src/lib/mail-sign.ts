/**
 * ►►► **Das Zeichen vor dem Betreff** (U86) – wer eine Nachricht sieht, auf einen Blick. ◄◄◄
 *
 * Kein Zeichen: alle im ERP. «Nur du», «Nur du und Mia»: eine persönliche Mail, auch kein weiterer Admin sieht sie.
 * «Vertraulich»: ein Schloss, das jemand gesetzt hat. Ohne Imports, damit `scripts/mail-sign.test.mjs` es prüft.
 */

type Someone = { object_id: number; name?: string };
export type Sign = { word: string; tip: string };

const first = (p: Someone) => (p.name ?? '').trim().split(/\s+/)[0] || String(p.object_id);
const and = (words: string[]) => (words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} und ${words[words.length - 1]}`);

/** `null` = alle sehen sie. `me`: die angemeldete Person – sie heisst «du» und steht zuerst. */
export function signOf(m: { personal?: Someone[] | null; viewers?: Someone[] | null }, me: number | null): Sign | null {
  if (m.personal) {
    const others = m.personal.filter((p) => p.object_id !== me);
    const you = others.length < m.personal.length;
    const names = others.length > 2 ? [`${others.length} weitere`] : others.map(first);
    const full = and([...(you ? ['du'] : []), ...others.map((p) => p.name || String(p.object_id))]);
    return { word: `Nur ${and([...(you ? ['du'] : []), ...names])}`,
      tip: `Persönliche Mail: im ERP ${you && !others.length ? 'siehst sie nur du' : `sehen sie nur ${full}`}, auch kein weiterer Admin` };
  }
  if (!m.viewers) return null;
  const names = m.viewers.map((v) => v.name).filter(Boolean).join(', ');
  return { word: 'Vertraulich', tip: names ? `Vertraulich – sehen: ${names} (und der Admin)` : 'Vertraulich – nur bestimmte Personen sehen es' };
}
