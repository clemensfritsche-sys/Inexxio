/**
 * ►►► **Ein fertiger Entwurf – in die Eingabe der Person** (Senden U20, Durchlauf 2). ◄◄◄
 *
 * «Senden» an einem Dokument schreibt nichts selbst: es legt den Entwurf hierher und springt zur
 * Person. Ihre Eingabe (`communication/composer`) nimmt ihn genau einmal – An, Betreff, Text,
 * «Betrifft», die Dokumente und – von «Rechnung stellen», «Offerte stellen» … am Auftrag – das Papier.
 * Den gleichen Weg nimmt jede Nachricht aus einem Vorschlag, auch Notiz und Anruf (`lib/open-message`). Gehalten wird
 * er bis dahin im Browser (`sessionStorage`, übersteht auch den Sprung vom «+» der Website ins ERP).
 */
import type { CancelIn, CreditIn, ReplaceIn } from '@/types';
import { GREETING } from '@/lib/vocab';

/** **Die vorbelegte Anrede einer Mail** (`hello`: in ihrer Sprache, `api.mailLetter`) – und der Text ohne sie: nur genau diese
 *  oder die deutsche geht weg, nie, was jemand selbst schrieb. */
export const greetingFor = (name: string, hello: string = GREETING) => `${hello} ${name}\n\n`;
export const withoutGreeting = (body: string, name: string, hello: string = GREETING) => {
  const set = [hello, GREETING].map((h) => greetingFor(name, h).trimEnd()).find((g) => body.startsWith(g));
  return set ? body.slice(set.length).trimStart() : body;
};

/** ►► **Die Werte der Offerte – EINE Stelle** für Vorschau, «Ohne Mail stellen» und die Mail (R1 Punkt 4): der
 *  Rumpf der Route (`OfferIn`) und der Entwurf der Mail entstehen aus denselben Eingaben. ◄◄ */
export function offerBody(until: string, share: { percent: number | null; amount: string | null }) {
  const body = { valid_until: until || null, deposit_percent: share.percent, deposit_amount: share.amount };
  const draft = { paper: 'offer' as const, valid_until: until, percent: share.percent, amount: share.amount };
  return { body, draft };
}

/** **Was die KI nicht wusste**, steht als «[prüfen: …]» im Text – so geht keine Mail hinaus. */
export const openGap = (body: string): string | null => /\[prüfen: ?([^\]]*)\]/i.exec(body)?.[1] ?? null;

export interface Ref { object_id: number; name: string }

/** **Welches Papier eine Mail freigibt** (`InvoiceIn.paper`, E4/E5a) – Rechnung, Offerte, Anzahlungs- oder
 *  Teilrechnung, Gutschrift, Storno (alle seine Papiere), eine ersetzte Rechnung (mit ihrer Gutschrift) oder Mahnung. */
export type PaperKind = 'invoice' | 'offer' | 'deposit' | 'partial' | 'credit' | 'cancel' | 'replace' | 'reminder';

/** Wie das Papier heisst – die Zeile in der Eingabe, der Knopf am Auftrag. Die Mahnung heisst je Stufe
 *  anders («Zahlungserinnerung» …) – das Wort ihrer Stufe reist im Entwurf mit (`InvoiceDraft.word`). */
export const PAPER_WORDS: Record<PaperKind, string> = {
  invoice: 'Rechnung', offer: 'Offerte', deposit: 'Anzahlungsrechnung', partial: 'Teilrechnung',
  credit: 'Gutschrift', cancel: 'Storno', replace: 'Rechnung', reminder: 'Mahnung',
};

/** **Das Papier einer Mail** – «Freigeben und senden» stellt es (`MessageIn.invoice`): der Auftrag,
 *  welches Papier (ohne Angabe die Rechnung), das Leistungsdatum bzw. der Zeitraum (ISO, leer = das
 *  Rechnungsdatum); bei der Offerte «gültig bis», bei Anzahlung und Teil der Anteil (Prozent ODER Betrag). */
export interface InvoiceDraft {
  order: Ref; service_from: string; service_to: string;
  paper?: PaperKind;
  valid_until?: string;
  percent?: number | null;
  amount?: string | null;
  /** E5a: die Gutschrift, der Storno bzw. die Nummer der Rechnung, die gemahnt wird. */
  credit?: CreditIn | null;
  cancel?: CancelIn | null;
  /** «Rechnung ersetzen»: welche, für wen, mit welcher Referenz. */
  replace?: ReplaceIn | null;
  /** «Ihre Referenz» – die Bestellnummer der Partei, nur auf diesem Papier. */
  reference?: string;
  reminder?: string | null;
  /** Das Wort des Papiers, wenn es nicht `PAPER_WORDS` ist (die Stufe einer Mahnung). */
  word?: string;
}

/** Die Papiere, die einen Anteil tragen: die Offerte (ihre Anzahlung), Anzahlungs- und Teilrechnung. */
const SHARED: PaperKind[] = ['offer', 'deposit', 'partial'];
/** Die Papiere mit «Ihre Referenz» am Entwurf (Storno und Ersetzen tragen sie in ihrem Rumpf). */
const REFERENCED: PaperKind[] = ['invoice', 'deposit', 'partial'];

/** Was der Dienst zu diesem Papier nimmt – dieselben Werte für Vorschau und Freigabe. Der Anteil geht bei
 *  jedem Papier mit, das einen trägt – auch bei der Offerte (R1 Punkt 4, Befund F2: dort ging er verloren). */
export function paperBody(d: InvoiceDraft) {
  const paper = d.paper ?? 'invoice';
  const shared = SHARED.includes(paper);
  return {
    paper,
    service_from: d.service_from || null, service_to: d.service_to || null,
    valid_until: paper === 'offer' ? d.valid_until || null : null,
    percent: shared ? d.percent ?? null : null,
    amount: shared ? d.amount || null : null,
    credit: paper === 'credit' ? d.credit ?? null : null,
    cancel: paper === 'cancel' ? d.cancel ?? null : null,
    replace: paper === 'replace' ? d.replace ?? null : null,
    reference: REFERENCED.includes(paper) ? d.reference?.trim() || null : null,
    reminder: paper === 'reminder' && d.reminder ? { invoice: d.reminder } : null,
  };
}

export interface MailDraft {
  /** Die Person, an deren Eingabe der Entwurf geht. */
  person: number;
  channel?: string;
  to: Ref[];
  subject: string;
  body: string;
  about: Ref[];
  documents: Ref[];
  /** «Rechnung stellen», «Offerte stellen» … am Auftrag – die Mail stellt das Papier beim Senden. */
  invoice?: InvoiceDraft;
  /** ►► **Aus einem Vorschlag** (`lib/open-message`) – ohne Angabe eine neue, offene Mail. ◄◄ */
  mode?: 'email' | 'phone' | 'internal';
  cc?: Ref[]; bcc?: Ref[];
  /** Das Schloss – `null` oder ohne Angabe: offen. */
  viewers?: Ref[] | null;
  /** Der Zeitpunkt (ISO), wenn der Vorschlag einen nennt. */
  at?: string | null;
  incoming?: boolean;
  delivery?: 'mail' | 'circular' | 'newsletter';
  closing?: string | null;
  /** Der Vorschlag, der mit dem Senden erledigt ist, und der Datensatz, an dem er steht. */
  handgriff?: number;
  place?: number;
  /** Was die Eingabe nicht zeigen kann – sie nennt es oben. */
  lost?: string[];
}

/** **Gehört die Nachricht auch an die Person, an der sie geschrieben wird?** Bei einem Vorschlag nur, wenn er sie
 *  nennt – sonst stünde sie dort, ohne dass es jemand sagte. */
export function staysHome(d: MailDraft): boolean {
  if (d.handgriff == null || d.place === d.person) return true;
  return d.about.some((r) => r.object_id === d.person);
}

const KEY = 'ix-mail-draft';
/** Ein Entwurf liegt bereit – eine offene Eingabe greift zu. */
export const MAIL_OFFERED = 'inexxio:mail-offered';

/** Wenn der Speicher fehlt (privates Fenster), hält ihn die Seite selbst. */
let kept: MailDraft | null = null;

export function offerMail(d: MailDraft): void {
  kept = d;
  write(JSON.stringify(d));
  window.dispatchEvent(new Event(MAIL_OFFERED));
}

/** Der bereitliegende Entwurf für diese Person – genau einmal. */
export function takeMail(person: number): MailDraft | null {
  const d = read() ?? kept;
  if (!d || d.person !== person) return null;
  kept = null;
  write(null);
  return d;
}

/** ►► **«Schreiben» aus der Liste** (Zeile zur Seite): die Eingabe dieser Person geht auf, sobald sie da ist – leer oder
 *  mit dem, was dort schon steht. Kein Entwurf, der einen angefangenen ersetzt. ◄◄ */
let asked: { person: number; at: number } | null = null;
export function askCompose(person: number): void {
  asked = { person, at: Date.now() };
  window.dispatchEvent(new Event(MAIL_OFFERED));
}
/** Soll die Eingabe dieser Person aufgehen? Genau einmal, und nur, solange man darauf wartet (15 s). */
export function takeAsk(person: number): boolean {
  if (asked?.person !== person) return false;
  const fresh = Date.now() - asked.at < 15_000;
  asked = null;
  return fresh;
}

function read(): MailDraft | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as MailDraft) : null;
  } catch {
    return kept;      // kein Speicher: was die Seite hält
  }
}

function write(raw: string | null): void {
  try {
    if (raw) sessionStorage.setItem(KEY, raw);
    else sessionStorage.removeItem(KEY);
  } catch {
    kept = raw ? (JSON.parse(raw) as MailDraft) : null;   // kein Speicher: die Seite hält ihn
  }
}
