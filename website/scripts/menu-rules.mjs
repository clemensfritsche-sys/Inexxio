// @ts-check
/** Die Regeln des Menüs am Handy, gelesen am gebauten HTML (check-site.mjs; Gegenprobe: menu.test.mjs). */

/** Der Ausschnitt ab `start` bis vor `end` – leer, wenn eines fehlt. */
const between = (/** @type {string} */ html, /** @type {string} */ start, /** @type {string} */ end) => {
  const a = html.indexOf(start);
  const b = a < 0 ? -1 : html.indexOf(end, a);
  return b < 0 ? '' : html.slice(a, b);
};
/** Die Seiten, auf die ein Ausschnitt führt (ohne Anker, Konto und ERP). */
const pagesOf = (/** @type {string} */ html) => new Set([...html.matchAll(/<a\b[^>]*>/g)].map((m) => m[0])
  .filter((a) => !/\srel="nofollow"|\shreflang=/.test(a))
  .map((a) => /\shref="(\/[^"#?]*)/.exec(a)?.[1] ?? '').filter(Boolean));

/**
 * Was am Menü einer Seite nicht stimmt.
 * @param {string} html
 * @returns {string[]}
 */
export function menuProblems(html) {
  const out = [];
  const menu = between(html, '<div class="mnav', '</header>');
  if (!menu) return ['das Menü am Handy fehlt im Kopf'];
  const wide = pagesOf(between(html, '<nav class="nav', '</nav>'));
  const levels = between(menu, '<div class="mnav__levels', '<div class="mnav__foot');
  const small = pagesOf(levels);
  for (const h of wide) if (!small.has(h)) out.push(`Menü am Handy: «${h}» fehlt, der Kopf hat es`);
  for (const h of small) if (!wide.has(h)) out.push(`Menü am Handy: «${h}» steht nicht im Kopf`);
  // Jede Ebene hat einen Weg hinein und mindestens zwei Seiten neben der Übersicht.
  for (const part of levels.split('<nav class="mlv mlv--sub').slice(1)) {
    const id = /\sid="([^"]+)"/.exec(part)?.[1] ?? '';
    if (!menu.includes(`data-mnav-in="${id}"`)) out.push(`Menü am Handy: die Ebene «${id}» öffnet niemand`);
    if (id !== 'menue-sprache' && pagesOf(part).size < 3) out.push(`Menü am Handy: die Ebene «${id}» hat nur eine Seite – der Bereich öffnet direkt`);
  }
  // «Alles zu …» steht als eigene Kachel zuoberst, wie am PC (U65) – nie als leise Zeile am Schluss.
  for (const m of levels.matchAll(/<a\b[^>]*\shref="([^"#]+)"[^>]*\sdata-mnav-in="([^"]+)"/g)) {
    const first = pagesOf(levels.split(` id="${m[2]}"`)[1]?.split('</nav>')[0] ?? '').values().next().value;
    if (first && first !== m[1]) out.push(`Menü am Handy: in «${m[2]}» steht «${first}» zuoberst statt der Übersicht «${m[1]}»`);
  }
  for (const m of menu.matchAll(/\sdata-mnav-in="([^"]+)"/g)) if (!menu.includes(` id="${m[1]}"`)) out.push(`Menü am Handy: die Ebene «${m[1]}» gibt es nicht`);
  const calls = [...menu.matchAll(/<a\b[^>]*\shref="tel:/g)].length;
  if (calls !== 2) out.push(`Menü am Handy: ${calls}-mal Anrufen statt zweimal (Körper und Fuss des Menüs)`);
  for (const m of menu.matchAll(/<img\b[^>]*>/g)) {
    if (!/\sloading="lazy"/.test(m[0]) || !/\sdata-menu-img\b/.test(m[0])) out.push(`Menü am Handy: das Bild lädt mit der Seite: ${m[0].slice(0, 80)}`);
  }
  return out;
}
