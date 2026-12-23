import { api } from '@/lib/api';
import { orderName } from '@/lib/record-name';
import { SEP } from '@/lib/words';

/**
 * ►►► **Einen Datensatz finden – Nummer oder Name, in der Form, die `ObjectSelect` kennt.** ◄◄◄
 *
 * Hier steht, was mehrere Masken gleich suchen. Eine Suche mit eigener Regel (nur Vorlagen mit
 * Fassung, nur freie Stücke, Personen und Firmen zusammen) steht bei ihrer Maske.
 */
export interface Choice { object_id: number; name: string }

const people = (q: string, limit?: number, staff?: boolean): Promise<Choice[]> => api.searchPeople(q, limit, staff)
  .then((rows) => rows.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));

/** Jede Person. */
export const findPeople = (q: string): Promise<Choice[]> => people(q);

/** Nur Personal. */
export const findStaff = (q: string): Promise<Choice[]> => people(q, 20, true);

/** Ein Dokument: «Art | Name». */
export const findDocuments = (q: string): Promise<Choice[]> => api.getDocuments(q, 20)
  .then((rows) => rows.map((d) => ({ object_id: d.object_id, name: `${d.art}${SEP}${d.name}` })));

/** Ein Artikel. */
export const findArticles = (q: string): Promise<Choice[]> => api.articles(q)
  .then((rows) => rows.map((a) => ({ object_id: a.object_id, name: a.name })));

/** Ein Auftrag. */
export const findOrders = (q: string): Promise<Choice[]> => api.orders(q)
  .then((rows) => rows.map((o) => ({ object_id: o.object_id, name: orderName(o) ?? '' })));
