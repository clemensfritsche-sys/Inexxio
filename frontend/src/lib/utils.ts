import { clsx, type ClassValue } from 'clsx';
import { NOTHING } from './when';

/** Klassen zusammensetzen (Bedingungen, Listen) – ohne Mischen: wer zwei widersprüchliche
 *  Klassen setzt, setzt eine zu viel. */
export function cn(...inputs: ClassValue[]) {
  return clsx(inputs);
}

/**
 * Betrag im Schweizer Zahlenformat – OHNE Währung («12'345.60»), EINE Formatier-Stelle.
 *
 * ►►► **Die Nachkommastellen kommen von der WÄHRUNG** (ISO 4217 «minor units») ◄◄◄ – JPY
 * null, KWD drei; der Aufrufer nennt sie (`decimals`), Vorgabe zwei.
 *
 * **Der Tausender-Trenner ist das gerade `'`** – festgeschrieben, weil ICU je nach Laufzeit
 * `’` oder `'` liefert (sonst Hydrations-Fehler).
 */
export function formatAmount(v: string | number | null | undefined,
                             decimals = 2): string {
  if (v == null || v === '') return NOTHING;
  return swiss(Number(v), decimals, decimals);
}

/** Eine Menge mit so vielen Nachkommastellen, wie sie hat (höchstens ``max``) – «540», «0.375». */
export function formatQuantityNumber(v: number, max: number): string {
  return swiss(v, 0, max);
}

/** Die eine Stelle, an der eine Zahl ihre Schweizer Schreibweise bekommt. */
function swiss(n: number, min: number, max: number): string {
  return n
    .toLocaleString('de-CH', { minimumFractionDigits: min, maximumFractionDigits: max })
    .replace(/\u2019/g, "'");
}

// Datum und Uhrzeit stehen in `lib/when`.

/** Anzeigename einer Person – **dieselbe Regel wie im Backend** (`UserProfile.display_name`):
 *  «Vorname Nachname» → E-Mail → Objektnummer. Eine Firma ist nie der Name einer Person. */
export function personFullName(user: { first_name?: string | null; last_name?: string | null }): string {
  return [user.first_name, user.last_name].filter(Boolean).join(' ');
}

export function userDisplayName(user: {
  first_name?: string | null; last_name?: string | null; email?: string | null; object_id?: number | null;
}): string {
  return personFullName(user) || user.email || formatObjectId(user.object_id);
}

/** **Die EINE Schreibweise einer Objektnummer in Text**: neunstellig, ohne Abstände – für Zeichenketten, Dateinamen,
 *  Links. In Dreiergruppen steht sie erst in der Ausgabe (`components/erp/ident-text`, `lib/ident`). */
export function formatObjectId(id: number | null | undefined): string {
  if (!id) return NOTHING;
  return String(id).padStart(9, '0');
}

/** **Leer heisst `null`** – was ein Formular als Text hält, geht leer als `null` an den Dienst
 *  (ein absichtlich gelöschtes Feld, nicht «unverändert»). */
export function nn(s: string): string | null {
  return s.trim() === '' ? null : s;
}
