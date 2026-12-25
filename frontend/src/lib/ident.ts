/**
 * ►►► **Kennungen lesbar: Objektnummer in Dreiergruppen, IBAN in Vierergruppen** (U56). ◄◄◄
 *
 * Gespeichert, gesendet und in Zeichenketten (`formatObjectId`, Dateinamen, Links, Onshape) stehen sie **ohne**
 * Abstände; erst die Ausgabe gruppiert sie. ►► Der Abstand ist dort CSS, kein Zeichen (`components/erp/ident-text`,
 * `.ix-id`) ◄◄: Markieren und Kopieren, die Suche des Browsers und der Screenreader sehen «100000216» – ohne einen
 * Eingriff in die Zwischenablage. Echte Abstände gibt es nur, wo ein Eingabefeld den Text hält (`groupNr`,
 * `groupIban`); dort kopiert das IBAN-Feld ohne sie (`iban-field`).
 *
 * Ohne Imports, damit `scripts/ident.test.mjs` die echte Quelle prüft. Server: `services/lookup.plain`, `domain/iban`.
 */

/** Eine Objektnummer (100000001–999999999), mit ihrer Fassung («-3») – nie ein Teil von etwas Längerem. */
const NR = String.raw`[1-9]\d{8}(?:-\d+)?(?![\w'’]|[.,]\d)`;
/** Eine IBAN, kompakt oder schon gruppiert. Der Rest am Ende trägt eine Ziffer – «… 3201 EUR» gehört nicht dazu. */
const IBAN = String.raw`[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]{4}){2,7}(?:[ \u00a0]?(?=[A-Z]{0,2}\d)[A-Z0-9]{1,3})?(?!\w)`;
/** Was davor stehen darf, wird mitgelesen statt zurückgeschaut: ältere iPhones kennen `(?<!…)` nicht. */
const EITHER = new RegExp(String.raw`(^|[^\w.'’-])(?:(${NR})|(${IBAN}))`, 'g');

/** Was zwischen den Ziffern stehen darf: jede Art Leerzeichen und Apostroph, ein Punkt vor drei Ziffern. */
const GAPS = /[\s'’‘ʼ]|\.(?=\d{3}(?!\d))/g;

const byThree = (nr: string) => [nr.slice(0, 3), nr.slice(3, 6), nr.slice(6)];
const byFour = (iban: string) => iban.match(/.{1,4}/g) ?? [];

/** Die Prüfziffern stimmen (ISO 7064, mod 97) – «KW52 2026 8000» sieht nur so aus. */
function ibanHolds(text: string): boolean {
  const t = plainIban(text);
  let rest = 0;
  for (const c of t.slice(4) + t.slice(0, 4)) {
    const n = parseInt(c, 36);
    rest = (rest * (n > 9 ? 100 : 10) + n) % 97;
  }
  return t.length >= 15 && rest === 1;
}

/** Die IBAN am Anfang des Treffers – steht dahinter noch ein Betrag («… 3201 1500 EUR»), gehört er nicht dazu. */
function realIban(text: string): string {
  let t = text;
  while (t.length >= 15 && !ibanHolds(t)) t = t.replace(/[ \u00a0]?[A-Z0-9]{1,4}$/, '');
  return t.length >= 15 ? t : '';
}

/** Ein Text in Stücken: gewöhnlicher Text, oder eine Kennung als ihre Gruppen. */
export type IdentPart = string | string[];

export function identParts(text: string): IdentPart[] {
  const out: IdentPart[] = [];
  let last = 0;
  for (const m of text.matchAll(EITHER)) {
    const at = m.index + m[1].length;
    const iban = m[2] ? '' : realIban(m[3]);
    if (!m[2] && !iban) continue;
    if (at > last) out.push(text.slice(last, at));
    out.push(m[2] ? byThree(m[2]) : byFour(plainIban(iban)));
    last = at + (m[2] ?? iban).length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

/** Derselbe Text mit echten, geschützten Abständen – nur für den Wert eines Eingabefelds, das nichts anderes kann. */
export function groupNr(text: string): string {
  return identParts(text).map((p) => (typeof p === 'string' ? p : p.join('\u00a0'))).join('');
}

/** Mit Abständen erst ab sechs Ziffern: «10 000» meint 10 000 kg, nicht jede Nummer mit «10000» darin. */
const GAPPED = 6;

/** ►► **Was jemand als Nummer tippt oder einfügt, ohne die Abstände** ◄◄ – «100 000 216», «100'000'216» und ein Teil
 *  davon («000 216»); anderer Text bleibt, wie er ist. */
export function plainNr(text: string): string {
  const t = text.trim();
  const bare = t.replace(GAPS, '');
  if (!/^(\d{9}-\d*|\d+)$/.test(bare)) return t;
  return bare !== t && bare.length < GAPPED ? t : bare;
}

/** Trifft die Suche diesen Text? So wie getippt oder als Nummer ohne Abstände – die eine Regel jeder Liste. */
export function identMatch(text: string, query: string): boolean {
  const hay = text.toLowerCase();
  const q = query.trim().toLowerCase();
  return hay.includes(q) || hay.includes(plainNr(q));
}

/** Die Ziffern einer Telefonnummer; das «(0)» in «+41 (0)79 …» wählt niemand. */
const digits = (phone: string) => phone.replace(/\(0\)|\D/g, '');

/** ►► **Die Ziffern einer getippten Telefonnummer ohne führende Nullen** ◄◄ – leer = keine: anderer Text, oder unter
 *  sechs Ziffern («00787» meint eine Objektnummer). Spiegel von `people.phone_core`. */
export function phoneCore(query: string): string {
  const core = /^[0-9\s+/().-]+$/.test(query) ? digits(query).replace(/^0+/, '') : '';
  return core.length >= 6 ? core : '';
}

/** Meint die Eingabe diese Telefonnummer? «079 …», «0041 79 …» und «+41 79 …» sind dieselbe. */
export function phoneMatch(phone: string | null | undefined, query: string): boolean {
  const core = phoneCore(query);
  return !!core && digits(phone ?? '').includes(core);
}

/**
 * **Eine getippte Objektnummer** (B14): neun Ziffern im Nummernkreis, mit oder ohne Abstände – sonst `null`. Findet
 * die Suche nichts, bietet der Feed «‹Nr› öffnen» an; ob es sie gibt, sagt der Server beim Öffnen.
 */
export function typedNumber(search: string): number | null {
  const bare = plainNr(search);
  if (!/^\d{9}$/.test(bare)) return null;
  const n = Number(bare);
  return n >= 100000001 ? n : null;
}

// ─── IBAN ────────────────────────────────────────────────────────────────────

/** Ohne Abstände, gross – so wird sie gespeichert und gesendet. */
export function plainIban(text: string): string {
  return text.replace(/[\s.-]/g, '').toUpperCase();
}

/** «CH93 0076 2011 6238 5295 7» – im Eingabefeld. */
export function groupIban(text: string): string {
  return byFour(plainIban(text)).join(' ');
}

/** Wie der Browser eine Eingabe nennt (`InputEvent.inputType`) – nur das Löschen zählt hier. */
type Kind = string | undefined;

/**
 * ►► **Ein Tastendruck im IBAN-Feld**: der Wert ohne Abstände und wo die Schreibmarke im gruppierten Text steht – sie
 * bleibt hinter demselben Zeichen, auch mitten in der Nummer. ◄◄ Wer nur einen Abstand löscht, löscht das Zeichen
 * daneben mit: sonst käme der Abstand zurück und die Taste täte nichts.
 */
export function typeIban(before: string, raw: string, caret: number, kind?: Kind): { value: string; caret: number } {
  let left = plainIban(raw.slice(0, caret));
  let right = plainIban(raw.slice(caret));
  if (kind?.startsWith('delete') && left + right === plainIban(before) && raw.length < groupIban(before).length) {
    if (kind.endsWith('Forward')) right = right.slice(1); else left = left.slice(0, -1);
  }
  const value = left + right;
  const gaps = Math.floor(Math.max(0, left.length - 1) / 4);
  // Am Ende einer vollen Gruppe steht die Marke hinter dem Abstand, sobald es weitergeht – dort tippt man weiter.
  const step = left.length > 0 && left.length % 4 === 0 && right && kind?.startsWith('insert') ? 1 : 0;
  return { value, caret: left.length + gaps + step };
}
