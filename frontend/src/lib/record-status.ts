import { AlertTriangle, Briefcase, CheckCircle2, Clock, Shield, Trash2, UserCircle, XCircle } from 'lucide-react';
import type { Article, CompanySettings, UserProfile } from '@/types';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { FREIGEGEBEN, INAKTIV, statusCfg } from '@/lib/process-status';
import { DOCUMENT_STATE_CATALOG, type DocumentState } from '@/lib/status-catalog';
import { STAFF_ROLES, lookup, type InstanceKind, type Role } from '@/lib/vocab';

/**
 * **Der Zustand eines ERP-Datensatzes – EINE Regel für alle Typen**; Feed und Detail lesen
 * dieselbe Funktion. Die Wörter stehen in `lib/process-status`; hier steht nur, *welchen*
 * Status ein Typ zeigt:
 *
 * - **Benutzer** → seine **Rolle** (grün: ein Datensatz in Betrieb ist gültig).
 * - **Artikel** → Freigegeben · Inaktiv (einen Entwurf gibt es nicht).
 * - **Auftrag** → Im Prozess · Abgeschlossen · Abgebrochen, vom Server abgeleitet.
 * - **Instanz** → **keinen** – der Zustand steht an der Einzelinstanz.
 * - **Unternehmen** → Freigegeben · Inaktiv.
 * - **Dokument** → sein abgeleiteter Zustand, aus dem eigenen Katalog (`DOCUMENT_STATE_CATALOG`).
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
const INACTIVE: StatusCfg = statusCfg(INAKTIV);

export function articleStatus(a: Pick<Article, 'status'>): StatusCfg {
  return statusCfg(a.status);
}

/** Der Auftragsstatus ist **abgeleitet** (`process.order_status`); «Freigegeben» ist eine
 *  Aktion, kein Zustand. */
export function orderStatus(o: { status?: string }): StatusCfg {
  return statusCfg(o.status ?? '');
}

export function organizationStatus(c: Pick<CompanySettings, 'is_active'>): StatusCfg {
  return c.is_active === false ? INACTIVE : statusCfg(FREIGEGEBEN);
}

/** Symbol je Zustand eines Dokuments – getippt gegen die generierten Werte: ein neuer Zustand im
 *  Backend ist hier ein Typfehler, bis er sein Symbol hat. */
const DOCUMENT_ICONS: Record<DocumentState, StatusCfg['icon']> = {
  freigegeben: CheckCircle2,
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

/** Der Zustand eines Dokuments – ein eigener Katalog, nicht der des Kerns (die Dokumente
 *  bleiben, wenn der Kern neu gebaut wird). Unbekanntes wird rot gemeldet, nicht schöngefärbt. */
export function documentStatus(d: { status: string }): StatusCfg {
  return DOCUMENT_CFG[d.status] ?? { label: d.status, ...TONE.danger, icon: AlertTriangle };
}

/** Instanz-Typ → Beschriftung; getippt gegen `InstanceKind` (generiert aus `models/instance.KINDS`). */
const KIND_LABEL: Record<InstanceKind, string> = {
  einzeln: 'Einzeln',
  batch: 'Charge',
};

export function kindLabel(kind: string): string {
  return lookup(KIND_LABEL, kind) ?? kind;
}
