import { AlertTriangle, Ban, Briefcase, CheckCircle2, Clock, Shield, Trash2, UserCircle, XCircle } from 'lucide-react';
import type { Article, CompanySettings, Order, Template, UserProfile } from '@/types';
import { WORDS } from '@/lib/words';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { DOCUMENT_STATE_CATALOG, ORDER_STATE_CATALOG, type DocumentState } from '@/lib/status-catalog';
import { PIECE_WORDS, STAFF_ROLES, lookup, type Role } from '@/lib/vocab';

/**
 * **Der Zustand eines ERP-Datensatzes – EINE Regel für alle Typen**; Feed und Detail lesen
 * dieselbe Funktion. Hier steht, *welchen* Status ein Typ zeigt:
 *
 * - **Benutzer** → seine **Rolle** (grün: ein Datensatz in Betrieb ist gültig).
 * - **Unternehmen** → Freigegeben · Inaktiv.
 * - **Dokument** → sein abgeleiteter Zustand, aus dem eigenen Katalog (`DOCUMENT_STATE_CATALOG`).
 * - **Auftrag** → sein abgeleiteter Zustand (`ORDER_STATE_CATALOG`); läuft er noch, kein Etikett.
 * - **Vorlage** → nur die Ausnahme: noch ohne Fassung (kein Auftrag kann nach ihr laufen).
 * - **Stück** → sein abgeleiteter Zustand (`PIECE_CFG`); in der Liste nur, was nicht «frei» ist.
 * - **Artikel** → nur die Ausnahme: ersetzt · eine Fassung wartet auf die zweite Person · ohne gültige Fassung.
 */

/**
 * ►►► **Drei Rollen, und sie sagen den ZUGANG** ◄◄◄ – Lieferant ↔ Kunde ist eine Eigenschaft
 * des Vorgangs, nicht der Person.
 */
export const ROLE_CFG: Record<Role, StatusCfg> = {
  admin: { label: 'Admin', ...TONE.done, icon: Shield },
  employee: { label: 'Mitarbeiter', ...TONE.done, icon: Briefcase },
  user: { label: 'Benutzer', ...TONE.done, icon: UserCircle },
};

export function userStatus(u: Pick<UserProfile, 'role'>): StatusCfg {
  return lookup(ROLE_CFG, u.role) ?? ROLE_CFG.user;
}

/**
 * ►►► **Darf diese Person ins ERP?** ◄◄◄ `domain/policy.STAFF_ROLES`, generiert (`lib/vocab`) –
 * erlaubend gefragt, damit ein unbekannter Rollenwert nicht hereinkommt.
 */
export function isStaff(role: string | null | undefined): boolean {
  return (STAFF_ROLES as readonly string[]).includes(role ?? '');
}

/** Ist das der Admin? – nur für Anzeigen; ob man etwas darf, sagt der Server. */
export function isAdmin(role: string | null | undefined): boolean {
  return role === 'admin';
}

/** «Ausser Betrieb» – dieselben zwei Wörter und derselbe Ton für Person und Gesellschaft. */
const INACTIVE: StatusCfg = { label: 'Inaktiv', ...TONE.danger, icon: Ban };
const OPEN: StatusCfg = { label: 'Freigegeben', ...TONE.done, icon: CheckCircle2 };

export function organizationStatus(c: Pick<CompanySettings, 'is_active'>): StatusCfg {
  return c.is_active === false ? INACTIVE : OPEN;
}

/** Symbol je Zustand eines Dokuments – getippt gegen die generierten Werte: ein neuer Zustand im
 *  Backend ist hier ein Typfehler, bis er sein Symbol hat. */
const DOCUMENT_ICONS: Record<DocumentState, StatusCfg['icon']> = {
  freigegeben: CheckCircle2,
  unterschrift_offen: Clock,
  unterschrift_angefragt: Clock,
  abgelehnt: XCircle,
  geloescht: Trash2,
};

const DOCUMENT_CFG: Record<string, StatusCfg> = Object.fromEntries(
  DOCUMENT_STATE_CATALOG.map((s) => [
    s.value,
    { label: s.label, ...TONE[s.tone], icon: lookup(DOCUMENT_ICONS, s.value) ?? CheckCircle2 },
  ]),
);

/** Der Zustand eines Dokuments – ein eigener Katalog, nicht der des Auftrags. Unbekanntes wird rot gemeldet, nicht schöngefärbt. */
export function documentStatus(d: { status: string }): StatusCfg {
  return DOCUMENT_CFG[d.status] ?? { label: d.status, ...TONE.danger, icon: AlertTriangle };
}

/** **Ein Auftrag zeigt nur, was vom Laufen abweicht**: fertig (Rechnung oder Zahlung offen), abgeschlossen,
 *  storniert, oder erst angefragt (ohne Zusage) – der Server leitet es ab (`services/order_status`), das Wort steht im Katalog. */
export function orderStatus(o: Pick<Order, 'state'>): StatusCfg | null {
  const s = ORDER_STATE_CATALOG.find((x) => x.value === o.state);
  return s ? { label: s.label, ...TONE[s.tone] } : null;
}

/** Ist der Auftrag zu Ende – fertig oder storniert? «Angefragt» wartet erst auf die Zusage. */
export function orderEnded(o: Pick<Order, 'state'>): boolean {
  return !!o.state && o.state !== 'angefragt';
}

const NO_VERSION: StatusCfg = { label: `Ohne ${WORDS.version}`, ...TONE.pending, icon: Clock };

/** **Eine Vorlage zeigt nur die Ausnahme** (Zielbild 7.3): ohne Fassung läuft kein Auftrag nach
 *  ihr – sonst kein Etikett. */
export function templateStatus(t: Pick<Template, 'versions'>): StatusCfg | null {
  return t.versions.length ? null : NO_VERSION;
}

const WAITING: StatusCfg = { label: 'Wartet auf zweite Person', ...TONE.pending, icon: Clock };
/** Ersetzt ist ein ruhiger Endzustand – grau, ohne Symbol; der Weg zum Nachfolger steht am Datensatz. */
const REPLACED: StatusCfg = { label: 'Ersetzt', ...TONE.closed };

/** **Ein Artikel zeigt nur die Ausnahme** (E8): ersetzt (R20), eine Fassung wartet auf die zweite Person (T9) oder
 *  es gilt noch keine Fassung – sonst kein Etikett. */
export function articleStatus(a: Pick<Article, 'versions' | 'replaced_by' | 'version_nr'>): StatusCfg | null {
  if (a.replaced_by) return REPLACED;
  if (a.versions.some((v) => v.state === 'waiting')) return WAITING;
  return a.version_nr ? null : NO_VERSION;
}

/**
 * ►►► **Der Zustand eines Stücks** als Etikett mit Wort (abgeleitet am Server, R14): nur «frei bei uns» zählt zum
 * Bestand; gesperrt ist rot, im Auftrag wartet, alles andere ist nicht da. ◄◄◄
 */
const PIECE_CFG: Record<keyof typeof PIECE_WORDS.state, StatusCfg> = {
  free: { label: PIECE_WORDS.state.free, ...TONE.done, icon: CheckCircle2 },
  blocked: { label: PIECE_WORDS.state.blocked, ...TONE.danger, icon: Ban },
  in_order: { label: PIECE_WORDS.state.in_order, ...TONE.pending, icon: Clock },
  scrapped: { label: PIECE_WORDS.state.scrapped, ...TONE.closed },
  void: { label: PIECE_WORDS.state.void, ...TONE.closed },
  used: { label: PIECE_WORDS.state.used, ...TONE.closed },
  built_in: { label: PIECE_WORDS.state.built_in, ...TONE.closed },
  person: { label: PIECE_WORDS.state.person, ...TONE.closed },
  customer: { label: PIECE_WORDS.state.customer, ...TONE.closed },
  rented: { label: PIECE_WORDS.state.rented, ...TONE.pending, icon: Clock },
  elsewhere: { label: PIECE_WORDS.state.elsewhere, ...TONE.closed },
};

export function pieceStatus(state: string): StatusCfg | undefined {
  return lookup(PIECE_CFG, state);
}
