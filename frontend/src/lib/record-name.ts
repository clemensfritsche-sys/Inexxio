import type { CompanySettings, UserProfile } from '@/types';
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
