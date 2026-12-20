/**
 * ►►► **Eine Mail mit Dokumenten – in die Eingabe der Person** (Senden U20, Durchlauf 2). ◄◄◄
 *
 * «Senden» an einem Dokument schreibt nichts selbst: es legt den Entwurf hierher und springt zur
 * Person. Ihre Eingabe (`communication/composer`) nimmt ihn genau einmal – An, Betreff, Text,
 * «Betrifft», die Dokumente und – von «Rechnung stellen», «Offerte stellen» … am Auftrag – das Papier. Gehalten
 * wird er bis dahin im Browser (`sessionStorage`), wie `lib/note-draft`.
 */
export interface Ref { object_id: number; name: string }

/** **Welches Papier eine Mail freigibt** (`InvoiceIn.paper`, E4) – Rechnung, Offerte, Anzahlungs- oder
 *  Teilrechnung. */
export type PaperKind = 'invoice' | 'offer' | 'deposit' | 'partial';

/** Wie das Papier heisst – die Zeile in der Eingabe, der Knopf am Auftrag. */
export const PAPER_WORDS: Record<PaperKind, string> = {
  invoice: 'Rechnung', offer: 'Offerte', deposit: 'Anzahlungsrechnung', partial: 'Teilrechnung',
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
}

/** Was der Dienst zu diesem Papier nimmt – dieselben Werte für Vorschau und Freigabe. */
export function paperBody(d: InvoiceDraft) {
  const paper = d.paper ?? 'invoice';
  return {
    paper,
    service_from: d.service_from || null, service_to: d.service_to || null,
    valid_until: paper === 'offer' ? d.valid_until || null : null,
    percent: paper === 'deposit' || paper === 'partial' ? d.percent ?? null : null,
    amount: paper === 'deposit' || paper === 'partial' ? d.amount || null : null,
  };
}

interface MailDraft {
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
