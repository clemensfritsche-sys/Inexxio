/**
 * ►►► **Eine Mail mit Dokumenten – in die Eingabe der Person** (Senden U20, Durchlauf 2). ◄◄◄
 *
 * «Senden» an einem Dokument schreibt nichts selbst: es legt den Entwurf hierher und springt zur
 * Person. Ihre Eingabe (`communication/composer`) nimmt ihn genau einmal – An, Betreff, Text,
 * «Betrifft» und die Dokumente. Gehalten
 * wird er bis dahin im Browser (`sessionStorage`), wie `lib/note-draft`.
 */
export interface Ref { object_id: number; name: string }

interface MailDraft {
  /** Die Person, an deren Eingabe der Entwurf geht. */
  person: number;
  channel?: string;
  to: Ref[];
  subject: string;
  body: string;
  about: Ref[];
  documents: Ref[];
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
