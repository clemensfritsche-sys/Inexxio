import { absentOn404, api } from '@/lib/api';
import { offerMail, type InvoiceDraft, type PaperKind, type Ref } from '@/lib/mail-draft';
import { tell } from '@/lib/notice';
import type { ProposedMessage } from '@/lib/proposal';

/**
 * ►►► **Die Nachricht eines Vorschlags – in die Eingabe der Person.** ◄◄◄
 *
 * Mail, Anruf, interne Nachricht und Notiz nehmen denselben Weg wie «Senden» an einem Dokument (`lib/mail-draft`): die
 * Eingabe öffnet ausgefüllt, geschrieben wird erst mit ihrem gewöhnlichen Knopf, und danach ist der Vorschlag erledigt.
 */

/** Personen mit ihrem Namen – fehlt er, steht die Nummer da. */
export const namedPeople = (ids: readonly number[]): Promise<Ref[]> => Promise.all(ids.map((id) =>
  api.searchPeople(String(id), 5).then(
    (found) => ({ object_id: id, name: found.find((p) => p.object_id === id)?.name || String(id) }),
    (e: unknown) => { tell(`Person ${id}`, 'Nicht geladen')(e); return { object_id: id, name: String(id) }; })));

/** Datensätze mit ihrem Namen – dieselbe Suche wie das Feld im Entwurf (Nummer oder Name). */
export const namedRecords = (ids: readonly number[]): Promise<Ref[]> => Promise.all(ids.map((id) =>
  api.documentTargets(String(id)).then(
    (found) => ({ object_id: id, name: found.find((r) => r.object_id === id)?.label ?? String(id) }),
    (e: unknown) => { tell(`Datensatz ${id}`, 'Nicht geladen')(e); return { object_id: id, name: String(id) }; })));

/**
 * **An welcher Person die Eingabe öffnet** – nur eine Person hat eine. Zuerst der Datensatz, an dem der Vorschlag steht,
 * wenn die Nachricht ihn nennt; `null` = keine Person dabei (die Notiz an einem Artikel).
 */
export async function hostOf(m: ProposedMessage, isPerson: (id: number) => Promise<boolean>): Promise<number | null> {
  const people = m.mode === 'internal' ? [] : [...m.to, ...m.cc, ...m.bcc];
  if (people.length) return people.includes(m.place) ? m.place : people[0];
  const near = [m.place, ...m.about, ...m.to].filter((id, i, all) => all.indexOf(id) === i);
  for (const id of near) if (await isPerson(id)) return id;
  return null;
}

/** Legt die Nachricht in die Eingabe und gibt die Person zurück, an der sie steht – oder `null`: dann hat dieser
 *  Datensatz keine Eingabe, und die Notiz wird an ihrer Karte abgelegt. */
export async function openMessage(m: ProposedMessage): Promise<number | null> {
  const found = await hostOf(m, (id) => api.resolveObject(id).then((r) => r.object_type === 'user', absentOn404));
  // Eine Mail ohne jede Person öffnet bei mir – der Empfänger fehlt, und die Eingabe fragt danach.
  const person = found ?? (m.mode === 'email' ? (await api.getMe()).object_id ?? null : null);
  if (person == null) return null;
  const [to, cc, bcc, viewers, about, documents, invoice] = await Promise.all([
    namedPeople(m.to), namedPeople(m.cc), namedPeople(m.bcc), m.viewers && namedPeople(m.viewers),
    namedRecords(m.about), namedRecords(m.documents), m.invoice ? invoiceOf(m.invoice) : undefined,
  ]);
  offerMail({
    person, mode: m.mode, channel: m.channel, to, cc, bcc, viewers, about, documents, invoice,
    subject: m.subject, body: m.body, at: m.at, incoming: m.incoming, delivery: m.delivery, closing: m.closing,
    handgriff: m.handgriff, lost: m.lost, place: m.place,
  });
  return person;
}

/** Das Papier, das die Mail stellt (`MessageIn.invoice`) – in der Form der Eingabe. */
async function invoiceOf(raw: Record<string, unknown>): Promise<InvoiceDraft | undefined> {
  const [order] = await namedRecords(typeof raw.order === 'number' ? [raw.order] : []);
  if (!order) return undefined;
  const text = (k: string) => (typeof raw[k] === 'string' ? raw[k] as string : '');
  const reminder = raw.reminder as { invoice?: string } | null | undefined;
  return {
    order, service_from: text('service_from'), service_to: text('service_to'),
    paper: (text('paper') || 'invoice') as PaperKind, valid_until: text('valid_until'),
    percent: raw.percent == null ? null : Number(raw.percent), amount: raw.amount == null ? null : String(raw.amount),
    credit: (raw.credit ?? null) as InvoiceDraft['credit'], cancel: (raw.cancel ?? null) as InvoiceDraft['cancel'],
    replace: (raw.replace ?? null) as InvoiceDraft['replace'], reference: text('reference'),
    reminder: reminder?.invoice ?? null,
  };
}
