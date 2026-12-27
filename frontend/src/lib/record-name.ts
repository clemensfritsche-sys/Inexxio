import type { CompanySettings, Order, UserProfile } from '@/types';
import { personFullName } from '@/lib/utils';

/**
 * **Der Name eines ERP-Datensatzes – EINE Regel für alle Typen.** Name · Objektnummer · Status;
 * den Typ sagt das Symbol, nie das Namensfeld.
 *
 * - **Benutzer** → Anzeigename (Vor-/Nachname, sonst E-Mail).
 * - **Unternehmen** → Firmenname.
 *
 * `null` heisst «(noch) kein Name» – die Oberfläche setzt ihren eigenen Platzhalter.
 */
export function userName(u: UserProfile): string | null {
  return personFullName(u) || null;
}

/**
 * ►►► **Unternehmensname · Abstand · Rechtsform** («Muster AG», nie «Muster AG AG»). ◄◄◄
 * Kommt fertig vom Server (`sites.legal_name`); der blosse Name ist der Rückfall.
 */
export function organizationName(
  c: Pick<CompanySettings, 'company_name'> & { legal_name?: string },
): string | null {
  return c.legal_name?.trim() || c.company_name?.trim() || null;
}

/**
 * **Ein Auftrag heisst wie sein Titel** – ohne Titel «für <Person>», wie ihn der Server nennt
 * (`record_labels._orders`); ohne beides `null`.
 */
export function orderName(o: Pick<Order, 'title' | 'party'>): string | null {
  return o.title?.trim() || (o.party.name ? `für ${o.party.name}` : null);
}

/** **Ein Stück in der Liste** – seine Bezeichnung und der Name des Artikels, ohne dessen Nummer davor («100000557-1 Schraube»):
 *  darunter steht die Nummer des Stücks, und am Handy bliebe vom Namen sonst nichts übrig. */
export const pieceName = (name: string): string => name.replace(/\b\d{9}-\d+ (?=\S)/, '');
