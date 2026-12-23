import type { Handgriff, HandgriffValue } from '@/types';
import { DELIVERY_LABELS } from '@/lib/vocab';

/**
 * ►►► **Was ein Vorschlag sagt – und wo er entschieden wird.** ◄◄◄
 *
 * Rein und ohne Browser: die Karte (`capture/handgriff-card`), die Entwürfe und die Eingabe der Kommunikation
 * lesen dieselben Funktionen. **Nichts wird still weggelassen**: jeder Wert steht auf der Karte (`valuesOf`), und was
 * ein Entwurf nicht darstellen kann, nennt er oben (`leftOver`). Ein älterer Dienst schickt die Worte nicht mit –
 * dann stehen die Felder so da, wie die Handlung sie nennt.
 *
 * Getestet in `scripts/proposal.test.mjs`.
 */

const MESSAGES = '/api/v1/erp/messages';
/** Die Kanäle im Haus – alles andere ist das Postfach einer Gesellschaft, also eine E-Mail. */
const CHANNEL_MODE: Record<string, Mode> = { phone: 'phone', intern: 'internal', note: 'internal' };
type Mode = 'email' | 'phone' | 'internal';

type Body = Record<string, unknown>;
const bodyOf = (h: Pick<Handgriff, 'body'>): Body =>
  (h.body && typeof h.body === 'object' && !Array.isArray(h.body) ? h.body as Body : {});

/** Steht nichts darin? `false` und `0` sind Angaben. */
const empty = (v: unknown) => v == null || v === '' || (Array.isArray(v) && !v.length);

/** Ein roher Wert als Text – ausgeschrieben, nie als JSON. */
export function plain(v: unknown): string {
  if (v == null) return '';
  if (typeof v === 'boolean') return v ? 'Ja' : 'Nein';
  if (Array.isArray(v)) return v.map(plain).filter(Boolean).join(', ');
  if (typeof v === 'object') {
    if ('$handgriff' in v) return `aus Vorschlag ${plain((v as { $handgriff: unknown }).$handgriff)}`;
    return Object.entries(v).filter(([, x]) => !empty(x)).map(([k, x]) => `${k}: ${plain(x)}`).join(', ');
  }
  return String(v);
}

/** ►► **Jeder Wert eines Vorschlags, in Worten** – vom Server; ohne ihn aus dem Wertesatz selbst. ◄◄ */
export function valuesOf(h: Handgriff): HandgriffValue[] {
  if (h.values) return h.values;
  return Object.entries(bodyOf(h)).filter(([, v]) => isChange(h) || !empty(v))
    .map(([field, v]) => ({ field, word: field, after: plain(v) }));
}

/**
 * ►► **Die Zeilen der Karte** – bei einer Nachricht zuerst, wohin sie geht: Art, An, Cc, Bcc, Betreff, Text, Dokumente; danach alles
 * Übrige («Betrifft», Schloss, Zeitpunkt …). Sonst jeder Wert der Reihe nach. ◄◄
 */
export function rowsOf(h: Handgriff): HandgriffValue[] {
  const rows = valuesOf(h);
  const m = messageOf(h);
  if (!m) return rows;
  const said = (field: string, list: string[] | undefined, ids: number[]) =>
    (list?.length ? list : ids.map(String)).join(', ') || rows.find((r) => r.field === field)?.after || '';
  const kind = m.mode === 'email' ? `E-Mail${m.channel ? ` aus dem Postfach ${m.channel.replace(/^c/, '')}` : ''}`
    : m.mode === 'phone' ? `Anruf, ${m.incoming ? 'wir wurden angerufen' : 'wir haben angerufen'}` : m.note ? 'Notiz' : 'Intern';
  const head: HandgriffValue[] = [
    { field: 'channel', word: 'Art', after: kind },
    { field: 'to', word: 'An', after: said('to', h.mail?.to, m.to) },
    { field: 'cc', word: 'Cc', after: said('cc', h.mail?.cc, m.cc) },
    { field: 'bcc', word: 'Bcc', after: said('bcc', h.mail?.bcc, m.bcc) },
    { field: 'subject', word: 'Betreff', after: h.mail?.subject || m.subject },
    { field: 'body', word: 'Text', after: h.mail?.body || m.body },
    { field: 'documents', word: 'Dokumente', after: said('documents', h.mail?.documents, m.documents) },
  ];
  const shown = [...head.map((r) => r.field), 'incoming', 'delivery'];
  return [...head.filter((r) => r.after),
    ...(m.delivery === 'mail' ? [] : [{ field: 'delivery', word: 'Versand', after: DELIVERY_LABELS[m.delivery] }]),
    ...rows.filter((r) => !shown.includes(r.field))];
}

/** Ändert er etwas, das es schon gibt (alt → neu), oder legt er etwas Neues an? */
export const isChange = (h: Pick<Handgriff, 'method'>) => h.method === 'PATCH' || h.method === 'PUT';

/** Der Satz, was noch fehlt – leer: vollständig. */
export function missingOf(h: Handgriff): string {
  return (h.missing || Object.values(h.missing_fields ?? {}).join(' ')).trim();
}

/** ►► **Wo er entschieden wird**: `take` an der Karte · `draft` im Entwurf bzw. in der Eingabe · `form` im Formular am
 *  Datensatz. **Eine E-Mail nie an der Karte** – auch wenn der Dienst nichts dazu sagt. ◄◄ */
export function opensOf(h: Handgriff, hasDraft: boolean): 'take' | 'draft' | 'form' {
  if (messageOf(h)?.mode === 'email') return 'draft';
  return h.opens ?? (hasDraft ? 'draft' : 'take');
}

/** Was die Karte tut: den Entwurf oder die Eingabe öffnen, an die Stelle im Datensatz führen, zur Karte dort führen – oder
 *  selbst übernehmen. */
export interface Plan {
  act: 'draft' | 'message' | 'form' | 'record' | 'take';
  /** Warum es noch nicht geht – leer: es geht. */
  locked: string;
  /** «Von Hand erledigt» steht daneben: das Formular am Datensatz meldet sich nicht zurück, und was unvollständig ist,
   *  trägt der Mensch selbst ein. */
  byHand: boolean;
}

/** ►►► **Die eine Entscheidung der Karte** – im Gespräch (`talk`) wird nie übernommen, nur geöffnet. ◄◄◄ */
export function planOf(h: Handgriff, at: 'talk' | 'record', hasDraft: boolean): Plan {
  const where = opensOf(h, hasDraft);
  const missing = missingOf(h);
  const message = messageOf(h);
  const open = h.state === 'open';
  const after = h.state === 'waiting' ? `Erst Vorschlag ${(h.waits_for ?? []).join(', ')} übernehmen` : '';
  if (message && (message.mode === 'email' || at === 'talk' || missing)) {
    return { act: 'message', locked: after, byHand: open && at === 'record' && !!missing };
  }
  if (where === 'draft' && hasDraft) return { act: 'draft', locked: after, byHand: false };
  if (where !== 'take') return { act: 'form', locked: '', byHand: open };
  if (at === 'talk') return { act: 'record', locked: '', byHand: false };
  return { act: 'take', locked: after || (missing && `Fehlt noch: ${missing}`), byHand: open && !!missing };
}

/** Wohin «Öffnen» am Datensatz springt – der Teil (`data-todo`), in dem das Formular steht. */
const PARTS: ReadonlyArray<readonly [RegExp, string]> = [
  [/\/(orders|companies)\/\d+\/money\/(bills|imports)/, 'ausgaben'],
  [/\/orders\/\d+\/(money|invoice|lines)/, 'geld'],
  [/\/versions$/, 'fassungen'],
];
export function spotOf(h: Pick<Handgriff, 'path' | 'object_id'>): { objectId: number; part?: string } {
  const nr = /\/(?:orders|companies|articles|templates|pieces|records|documents)\/(\d{9})(?:\/|$)/.exec(h.path);
  return { objectId: nr ? Number(nr[1]) : h.object_id, part: PARTS.find(([rule]) => rule.test(h.path))?.[1] };
}

/** ►► **Die Abweisung am richtigen Wert**: je Zeile der Satz des Servers (`lines.0.price` steht bei `lines`), dazu, was zu
 *  keiner Zeile gehört – das steht darunter, nie nirgends. ◄◄ */
export function placeErrors(rows: readonly { field: string; word: string }[], fields: Record<string, string>) {
  const at: Record<string, string[]> = {};
  const rest: string[] = [];
  for (const [key, said] of Object.entries(fields)) {
    // Der Server nennt den genauen Pfad und dazu das Feld oben – einmal genügt.
    if (Object.keys(fields).some((k) => k.startsWith(`${key}.`) && fields[k] === said)) continue;
    const row = rows.find((r) => r.field === key || key.startsWith(`${r.field}.`));
    if (row) (at[row.field] ??= []).push(said);
    else rest.push(said);
  }
  return { at, rest };
}

/** Noch keine Nummer: der Platzhalter auf einen anderen Vorschlag – kein Feld kann ihn zeigen. */
const pending = (v: unknown) => !!v && typeof v === 'object' && '$handgriff' in v;

/** Was ein Entwurf vom Vorschlag bekommt: der ganze Wertesatz und seine Worte. */
export interface Proposal { body: Body; values: HandgriffValue[] }

export const proposalOf = (h: Handgriff): Proposal => ({ body: bodyOf(h), values: h.values ?? [] });

/**
 * ►►► **Was der Entwurf nicht übernimmt** – EINE Funktion für jeden Entwurf und die Eingabe. ◄◄◄ `used` = die Felder, die er
 * wirklich zeigt; jedes andere mit einem Wert kommt zurück, in den Worten des Servers.
 */
export function leftOver(p: Proposal | null | undefined, used: readonly string[]): string[] {
  if (!p) return [];
  return Object.entries(p.body).filter(([k, v]) => (!used.includes(k) || pending(v)) && !empty(v)).map(([k, v]) => {
    const said = p.values.find((x) => x.field === k);
    return `${said?.word || k}: ${said?.after || plain(v)}`;
  });
}

/** Eine Nachricht, die ein Vorschlag schreibt – Datensätze noch als Nummern (`lib/open-message` holt die Namen). */
export interface ProposedMessage {
  handgriff: number;
  mode: Mode;
  /** Wissen an einem Datensatz, an niemanden. */
  note: boolean;
  /** Der Datensatz, an dem der Vorschlag steht. */
  place: number;
  /** Das Postfach, aus dem sie hinausgeht – nur bei einer E-Mail. */
  channel?: string;
  to: number[]; cc: number[]; bcc: number[]; about: number[]; documents: number[];
  /** Das Schloss: `null` = offen; unlesbar heisst zu (`[]` = nur ich). */
  viewers: number[] | null;
  subject: string; body: string;
  /** Zeitpunkt (ISO): später senden, erinnern – oder wann der Anruf war. */
  at: string | null;
  incoming: boolean;
  delivery: 'mail' | 'circular' | 'newsletter';
  closing: string | null;
  invoice: Body | null;
  lost: string[];
}

const LISTS = ['to', 'cc', 'bcc', 'about', 'documents'] as const;

/** ►► **Die Nachricht eines Vorschlags** (`POST /erp/messages`) – ganz: Empfänger, Text, Dokumente, «Betrifft», Schloss.
 *  Sonst `null`. Was die Eingabe nicht zeigen kann, steht in `lost`. ◄◄ */
export function messageOf(h: Handgriff): ProposedMessage | null {
  if (h.method !== 'POST' || h.path !== MESSAGES) return null;
  const b = bodyOf(h);
  const channel = typeof b.channel === 'string' ? b.channel : '';
  const mode = CHANNEL_MODE[channel] ?? 'email';
  const lists = Object.fromEntries(LISTS.map((k) => [k, numbersOf(b[k])])) as Record<(typeof LISTS)[number], number[]>;
  const delivery = b.delivery === 'circular' || b.delivery === 'newsletter' ? b.delivery : 'mail';
  const single = delivery === 'mail';
  const spread = mode === 'email' && !single && lists.to.length > 1;
  const at = timeOf(b.at, mode);
  // Nur, was die Eingabe bei dieser Art wirklich zeigt, gilt als übernommen.
  const used = ['channel', 'subject', 'body', 'viewers', 'incoming',
    ...LISTS.filter((k) => shows(k, mode, single, lists[k].length) && whole(b[k], lists[k])),
    ...(single || spread ? ['delivery'] : []),
    ...(at || !b.at || mode === 'email' ? ['at'] : []),
    ...(mode === 'email' ? ['closing', ...(single && hasOrder(b.invoice) ? ['invoice'] : [])] : [])];
  return {
    handgriff: h.id, mode, place: h.object_id, ...lists,
    note: mode === 'internal' && empty(b.to),
    channel: mode === 'email' && channel ? channel : undefined,
    viewers: lockOf(b.viewers),
    subject: plain(b.subject), body: plain(b.body), at, incoming: b.incoming === true, delivery,
    closing: typeof b.closing === 'string' ? b.closing : null,
    invoice: mode === 'email' && hasOrder(b.invoice) ? b.invoice : null,
    lost: leftOver(proposalOf(h), used),
  };
}

/** ►► **Eine Notiz aus einem Vorschlag** (an niemanden) – oder `null`. ◄◄ */
export function noteOf(h: Handgriff): ProposedMessage | null {
  const m = messageOf(h);
  return m?.note ? m : null;
}

/** Nennt das Papier seinen Auftrag? Ohne ihn könnte die Mail es nicht stellen. */
const hasOrder = (raw: unknown): raw is Body => !!raw && typeof raw === 'object' && typeof (raw as Body).order === 'number';

/** Zeigt die Eingabe diese Liste bei dieser Art? Ein Anruf hat genau eine Person, nur eine gewöhnliche Mail trägt Dokumente. */
function shows(k: (typeof LISTS)[number], mode: Mode, single: boolean, n: number): boolean {
  if (k === 'to') return mode !== 'phone' || n <= 1;
  if (k === 'about') return single;
  return mode === 'email' && single;
}

/** Kam jeder Eintrag als Nummer an? Ein Platzhalter auf einen anderen Vorschlag ist noch keine. */
const whole = (raw: unknown, got: number[]) => empty(raw) || (Array.isArray(raw) && raw.length === got.length);

/** Der Zeitpunkt – ein vergangener sagt nur beim Anruf etwas (wann er war). */
function timeOf(raw: unknown, mode: Mode): string | null {
  const t = typeof raw === 'string' ? Date.parse(raw) : NaN;
  if (Number.isNaN(t)) return null;
  return mode === 'phone' || t > Date.now() ? new Date(t).toISOString() : null;
}

/** ►► **Das Schloss aus einem Wertesatz** – Liste oder JSON-Text; leer heisst offen, unlesbar heisst zu. ◄◄ */
export const lockOf = (raw: unknown): number[] | null => (raw == null || raw === '' ? null : numbersOf(raw));

/** Die Nummern einer Liste (`[n]`, `[{object_id: n}]`, auch als JSON-Text wie in der Form) – ein Platzhalter
 *  `{"$handgriff": n}` ist noch keine und fällt weg. */
export function numbersOf(refs: unknown): number[] {
  let list = refs;
  if (typeof list === 'string') {
    try { list = JSON.parse(list); } catch { return []; }   // kein JSON: keine Nummer – der Entwurf fragt
  }
  if (!Array.isArray(list)) return [];
  return list.map((r) => (r && typeof r === 'object' ? (r as { object_id?: unknown }).object_id : r))
    .filter((n): n is number => typeof n === 'number');
}
