/**
 * **WANN — die eine Datums-Ausgabe des Hauses.** Jede Datums-Anzeige läuft hier durch; ein
 * Wächter verbietet jede zweite Formatierung.
 *
 * - **`when()` – «wann war das?»**: die Auskunft («gerade eben», «vor 3 Stunden»,
 *   «Gestern», danach das Datum).
 * - **`day()` – «welcher Tag steht auf dem Papier?»**: die Tatsache (Beleg, MWSTG Art. 26).
 *   Zwei Formen **einer** Regel, ein Namensstamm.
 * - **Die volle Tatsache steht IMMER im Hover** (`whenTitle`, `formatWhen`).
 * - **Die Wörter stehen HIER, nicht im ICU** – sonst sähe dieselbe Angabe je nach Laufzeit
 *   anders aus («Sep.»/«Sept.»).
 */

/** Die Monatskürzel – festgeschrieben, siehe oben. */
const MONTHS = ['Jan.', 'Feb.', 'März', 'Apr.', 'Mai', 'Juni',
                'Juli', 'Aug.', 'Sep.', 'Okt.', 'Nov.', 'Dez.'] as const;

/** Was dasteht, wo es nichts gibt – dieselbe Antwort wie überall im ERP. */
export const NOTHING = '—';

/** Ab hier ist «vor N Tagen» keine Auskunft mehr, sondern eine Rechenaufgabe. */
const NEAR_DAYS = 7;

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/** «gerade eben» – darunter ist jede Zahl eine erfundene Genauigkeit. */
const JUST_NOW = 'gerade eben';

/** Singular und Plural als **Angabe**, nicht als Rechnung – deutsche Beugung ist keine
 *  Zeichenkettenoperation. */
const MINUTES: [string, string] = ['Minute', 'Minuten'];
const HOURS: [string, string] = ['Stunde', 'Stunden'];
const DAYS: [string, string] = ['Tag', 'Tagen'];

/** «vor 3 Stunden» ↔ «in 3 Stunden» – die Richtung sagt das Vorzeichen. */
function ago(n: number, [one, many]: [string, string], past: boolean): string {
  const word = n === 1 ? one : many;
  return past ? `vor ${n} ${word}` : `in ${n} ${word}`;
}

function parse(value: string | Date | null | undefined): Date | null {
  if (!value) return null;
  // Ein reines Datum («2026-09-13») ist ein **Kalendertag**, keine UTC-Mitternacht: als
  // solche gelesen wäre es in der Schweiz der Vortag um 02:00.
  const d = typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? new Date(`${value}T00:00:00`)
    : new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

const pad = (n: number) => String(n).padStart(2, '0');

/** Wie viele **Kalendertage** liegen dazwischen? Gestern 23:50 ist «gestern», auch wenn
 *  es sieben Stunden her ist – 24-Stunden-Blöcke beantworten eine andere Frage. */
function calendarDays(from: Date, to: Date): number {
  const a = new Date(from.getFullYear(), from.getMonth(), from.getDate());
  const b = new Date(to.getFullYear(), to.getMonth(), to.getDate());
  return Math.round((b.getTime() - a.getTime()) / 86_400_000);
}

/** **Der Tag, wie er auf dem Papier steht** – «13.09.2026». Ohne Wert: «—». */
export function day(value: string | Date | null | undefined): string {
  const d = parse(value);
  if (!d) return NOTHING;
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()}`;
}

/**
 * **Tag und Uhrzeit** – «13.09.2026, 17:58». Die volle Tatsache, wie sie in den Hover
 * gehört. Ohne Wert: `undefined` (dann gibt es keinen Hover, statt eines leeren).
 */
export function whenTitle(value: string | Date | null | undefined): string | undefined {
  const d = parse(value);
  if (!d) return undefined;
  return `${day(d)}, ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** **Nur die Uhrzeit** – «17:58», wo der Tag schon darüber steht (Verlauf). */
export function whenTime(value: string | Date | null | undefined): string {
  const d = parse(value);
  return d ? `${pad(d.getHours())}:${pad(d.getMinutes())}` : NOTHING;
}

/**
 * ►►► **«Wann war das?» – die Aussage, nicht die Zahl.** ◄◄◄
 *
 * ==================  ====================================================
 * unter einer Minute  `gerade eben`
 * unter einer Stunde  `vor 12 Minuten`
 * unter einem Tag     `vor 3 Stunden`
 * gestern             `Gestern`
 * 2–6 Tage her        `vor 3 Tagen`
 * älter, dieses Jahr  `13. Sep.` – die Jahreszahl sagt nichts Neues
 * anderes Jahr        `13. Sep. 2025`
 * morgen              `Morgen`
 * 2–6 Tage voraus     `in 5 Tagen`
 * weiter voraus       `13. Sep.` bzw. `13. Sep. 2027`
 * ==================  ====================================================
 *
 * Die genauere Aussage gewinnt («vor 20 Stunden» vor «Gestern»). **Ein reines Datum kennt
 * keine Uhrzeit** – es sagt «Heute» und überspringt die Stunden. `now` macht die Funktion rein.
 */
export function when(value: string | Date | null | undefined,
                     now: Date = new Date()): string {
  const d = parse(value);
  if (!d) return NOTHING;
  const dayOnly = typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value);
  const gap = now.getTime() - d.getTime();
  const past = gap >= 0;
  const abs = Math.abs(gap);
  if (!dayOnly && abs < MINUTE) return JUST_NOW;
  if (!dayOnly && abs < HOUR) return ago(Math.floor(abs / MINUTE), MINUTES, past);
  if (!dayOnly && abs < DAY) return ago(Math.floor(abs / HOUR), HOURS, past);
  const n = calendarDays(now, d);
  if (n === 0) return 'Heute';
  if (n === -1) return 'Gestern';
  if (n === 1) return 'Morgen';
  if (n < 0 && n > -NEAR_DAYS) return ago(-n, DAYS, true);
  if (n > 0 && n < NEAR_DAYS) return ago(n, DAYS, false);
  const short = `${d.getDate()}. ${MONTHS[d.getMonth()]}`;
  return d.getFullYear() === now.getFullYear() ? short : `${short} ${d.getFullYear()}`;
}

/**
 * **Der Kalendertag eines Zeitpunkts als Aussage** – «Heute», «Gestern», «13. Sep.»; die
 * Stunden-Kaskade gilt hier nicht, gefragt ist der Tag (z. B. die Trennzeile eines
 * Verlaufs). Gerechnet wird in der Ortszeit, wie bei `day()`.
 */
export function whenDay(value: string | Date | null | undefined,
                        now: Date = new Date()): string {
  const d = parse(value);
  if (!d) return NOTHING;
  return when(`${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`, now);
}

/**
 * **Beides in einem Zug** – die Aussage und die Tatsache für den Hover.
 *
 * ```tsx
 * const w = formatWhen(entry.created_at);
 * <span data-tip={w.title}>{w.text}</span>
 * ```
 */
export function formatWhen(value: string | Date | null | undefined,
                           now: Date = new Date()): { text: string; title?: string } {
  return { text: when(value, now), title: whenTitle(value) };
}

// ─── Kalendertage als Text (Zeiterfassung) ───────────────────────────────────────────

/** Ein Tag im Satz: «gestern», «heute», «morgen», sonst «2. Dez.» – nie «vor 3 Tagen», das passt nach keinem Vorwort. */
export function dayInText(value: string | Date, now: Date = new Date()): string {
  const d = parse(value);
  if (!d) return NOTHING;
  const n = calendarDays(now, d);
  if (Math.abs(n) <= 1) return ['gestern', 'heute', 'morgen'][n + 1];
  const short = `${d.getDate()}. ${MONTHS[d.getMonth()]}`;
  return d.getFullYear() === now.getFullYear() ? short : `${short} ${d.getFullYear()}`;
}

/** Ein naher Tag kurz: «heute», «morgen», in dieser Woche «Do», sonst «13. Jan.» – für eine Zeile auf der Linie. */
export function dayNear(value: string | Date, now: Date = new Date()): string {
  const d = parse(value);
  const n = d ? calendarDays(now, d) : 0;
  return d && n > 1 && n < NEAR_DAYS ? WEEKDAYS_LONG[d.getDay()].slice(0, 2) : dayInText(value, now);
}

/** **Seit wann, ab wann** – das Datum einer Aufgabe mit seinem Wort: «seit gestern», «seit 2. Dez.», «ab 3. Jan.». */
export function sinceDay(value: string | Date | null | undefined, now: Date = new Date()): string | null {
  const d = parse(value);
  return d && value ? `${calendarDays(now, d) > 0 ? 'ab' : 'seit'} ${dayInText(value, now)}` : null;
}

/** **Der Termin eines Schritts** – «Termin heute», «Termin 23. Dez.», «Termin 23. Dez. bis 24. Dez.». */
export function planned(from: string, to: string | null | undefined, now: Date = new Date()): string {
  return `Termin ${dayInText(from, now)}${to ? ` bis ${dayInText(to, now)}` : ''}`;
}

const WEEKDAYS_LONG = ['Sonntag', 'Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag'];
const MONTHS_LONG = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August',
  'September', 'Oktober', 'November', 'Dezember'];

/** «Freitag, 23.10.2026» – der Titel eines Tages. */
export function dayTitle(value: string | Date | null | undefined): string {
  const d = parse(value);
  return d ? `${WEEKDAYS_LONG[d.getDay()]}, ${day(d)}` : NOTHING;
}

/** «05.10.» – ein Tag in einer Spanne, das Jahr steht daneben. */
export function dayShort(value: string | Date | null | undefined): string {
  const d = parse(value);
  return d ? `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.` : NOTHING;
}

/** **Ein Tag oder eine Spanne, wie auf dem Papier** – «19.12.2026», «01.12.–15.12.2026» (gleiches
 *  Jahr: es steht einmal), sonst beide Tage ganz. Ohne Ende oder gleiches Ende: der eine Tag. */
export function daySpan(from: string | Date | null | undefined, to?: string | Date | null): string {
  const a = parse(from);
  const b = parse(to);
  if (!a) return NOTHING;
  if (!b || day(a) === day(b)) return day(a);
  return a.getFullYear() === b.getFullYear() ? `${dayShort(a)}–${day(b)}` : `${day(a)}–${day(b)}`;
}

/** **Ein Tag ausgeschrieben** – «1. Februar 2027» (wie in den Mails, `core/clock.written`). */
export function dayWritten(value: string | Date | null | undefined): string {
  const d = parse(value);
  return d ? `${d.getDate()}. ${MONTHS_LONG[d.getMonth()]} ${d.getFullYear()}` : NOTHING;
}

/** **Der Erste des nächsten Monats** als «JJJJ-MM-TT» – der Vorschlag für einen Stichtag, der am
 *  1. eines Monats liegen muss. */
export function nextMonthFirst(now: Date = new Date()): string {
  return today(new Date(now.getFullYear(), now.getMonth() + 1, 1));
}

/** **Der Erste dieses Monats** als «JJJJ-MM-TT» – der Vorschlag für die ersten Sätze und den ersten Vertrag. */
export function monthFirst(now: Date = new Date()): string {
  return today(new Date(now.getFullYear(), now.getMonth(), 1));
}

/** «Oktober 2026» aus «2026-10». */
export function monthTitle(month: string): string {
  const [y, m] = month.split('-').map(Number);
  return `${MONTHS_LONG[m - 1] ?? ''} ${y}`;
}

/** **Ein Tag, n Tage später** (oder früher) als «JJJJ-MM-TT» – ohne Wert der heutige. */
export function addDays(iso: string, n: number): string {
  const [y, m, d] = iso.split('-').map(Number);
  return today(new Date(y, m - 1, d + n));
}

/** **Heute als «JJJJ-MM-TT»** (Kalendertag hier, nicht UTC) – z. B. die Grenze eines Datumsfelds. */
export function today(now: Date = new Date()): string {
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/**
 * ►►► **Ein Tag, wie man ihn tippt** → «JJJJ-MM-TT» (ein Tag, den es gibt), sonst `null`. ◄◄◄
 * Reihenfolge immer Tag.Monat: «3.12.2026», «03.12.26», «3.12» (= laufendes Jahr), «031226»,
 * «03122026», «0312» (= laufendes Jahr). Die eine Lesart für jedes Datumsfeld (B40).
 */
export function parseDay(text: string, now: Date = new Date()): string | null {
  const t = text.trim().replace(/\.$/, '');
  let m = /^(\d{1,2})\.(\d{1,2})(?:\.(\d{2}|\d{4}))?$/.exec(t);
  if (!m && /^\d+$/.test(t) && [4, 6, 8].includes(t.length)) {
    m = ['', t.slice(0, 2), t.slice(2, 4), t.slice(4) || undefined] as unknown as RegExpExecArray;
  }
  if (!m) return null;
  const year = m[3] == null ? now.getFullYear() : m[3].length === 2 ? 2000 + Number(m[3]) : Number(m[3]);
  const [d, mo, y] = [Number(m[1]), Number(m[2]), year];
  const day = new Date(Date.UTC(y, mo - 1, d));
  if (day.getUTCDate() !== d || day.getUTCMonth() !== mo - 1 || y < 1900 || y > 2100) return null;
  return `${y}-${pad(mo)}-${pad(d)}`;
}

/**
 * **Die Punkte kommen von selbst** – beim Tippen eines Datums wie beim Doppelpunkt der Uhrzeit
 * (`lib/clock.typeClock`): nach zwei Ziffern für Tag und Monat steht der Punkt da («0312» →
 * «03.12.»); ein selbst getippter Punkt schliesst den Teil («3.» → Tag 3). Beim Löschen bleibt
 * der Text, wie er ist.
 */
export function typeDay(prev: string, next: string): string {
  if (next.length < prev.length) return next;
  let out = '';
  let part = 0;
  let dots = 0;
  // Ein anderes Trennzeichen (`/` `-` Leerschlag) gilt wie ein Punkt: «1/5/1980» ist der 1. Mai.
  for (const ch of next.replace(/[/\s,-]/g, '.').replace(/[^\d.]/g, '')) {
    if (ch === '.') {
      if (part > 0 && dots < 2) { out += '.'; dots += 1; part = 0; }
      continue;
    }
    if (dots < 2 && part === 2) { out += '.'; dots += 1; part = 0; }
    if (dots === 2 && part === 4) break;
    out += ch;
    part += 1;
  }
  return dots < 2 && part === 2 ? `${out}.` : out;
}
