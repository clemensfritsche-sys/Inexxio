'use client';

import { createContext, useContext } from 'react';
import type { Handgriff } from '@/types';
import type { Creatable } from '@/components/erp/feed-panel';
import type { ComposeSeed } from '@/components/erp/compose-chat';

/** Ein Entwurf, den ein Handgriff öffnet – die Werte vorausgefüllt, `handgriff` wird erledigt,
 *  sobald der Entwurf freigegeben ist. */
export interface DraftFromHandgriff {
  kind: 'user' | 'organization' | 'document' | 'template' | 'order' | 'article';
  /** Die einfachen Werte als Text (Felder des Entwurfs). */
  values: Record<string, string>;
  /** **Der ganze Wertesatz**, wie die KI ihn vorbereitete. */
  body?: Record<string, unknown>;
  /** Die Datensätze, an denen ein Dokument hängen soll (`refs`) – schon als Nummern, also erst,
   *  wenn der Vorschlag davor übernommen ist. */
  refs: number[];
  handgriff: number;
  /** Ein Vorschlag «Verfassen»: das Gespräch und/oder das fertige Papier. */
  compose?: ComposeSeed;
  /** Das Schloss (`viewers`): wer es sehen darf – `null` = offen. */
  viewers: number[] | null;
}

/**
 * **Wo das ERP einen Entwurf hat** – überall, wo es «Neu anlegen» gibt (Person, Firma, Dokument,
 * Vorlage, Auftrag): die Anlage-Route der Handlung ist der Schlüssel. Der Entwurf öffnet
 * ausgefüllt; mit «Freigeben» ist der Vorschlag erledigt.
 */
const COMPOSE = '/api/v1/erp/documents/compose';
const DRAFTS: Record<string, DraftFromHandgriff['kind']> = {
  '/api/v1/erp/records': 'user',
  '/api/v1/admin/companies': 'organization',
  '/api/v1/erp/documents': 'document',
  '/api/v1/erp/templates': 'template',
  '/api/v1/erp/orders': 'order',
  '/api/v1/erp/articles': 'article',
  // Verfassen speichert nichts – der Vorschlag öffnet den Dokument-Entwurf mit dem Papier.
  [COMPOSE]: 'document',
};

/** Welche Anlage der Feed zu einem Entwurf öffnet – die eine Zuordnung (ERP und Website-«+»). */
export const CREATABLE_OF: Record<DraftFromHandgriff['kind'], Creatable> = {
  user: 'person', organization: 'company', document: 'document', template: 'template', order: 'order',
  article: 'article',
};

/** ►► **Der Entwurf zu einem Vorschlag** – oder `null`, wenn das ERP dafür keinen hat. Die eine
 *  Ableitung: die Karte im Gespräch und die Feed-Seite (auch vom «+» der Website) lesen sie. ◄◄ */
export function draftFrom(h: Handgriff): DraftFromHandgriff | null {
  const kind = h.method === 'POST' ? DRAFTS[h.path] : undefined;
  if (!kind) return null;
  const body = (h.body && typeof h.body === 'object' ? h.body : {}) as Record<string, unknown>;
  // Die einfachen Werte als Text für die Felder; ein Verweis auf einen anderen Vorschlag
  // ({"$handgriff": n}) ist noch keine Nummer und bleibt leer, bis jener übernommen ist.
  const values = Object.fromEntries(Object.entries(body)
    .filter(([, v]) => typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean')
    .map(([k, v]) => [k, String(v)]));
  const compose = h.path === COMPOSE ? {
    turns: (Array.isArray(body.turns) ? body.turns : []) as ComposeSeed['turns'],
    current: (body.current && typeof body.current === 'object' ? body.current : null) as ComposeSeed['current'],
    ...(Array.isArray(body.signers) ? { signers: numbersOf(body.signers) } : {}),
  } : undefined;
  // Das Schloss wie die Referenzen: als Liste oder als JSON-Text (so nimmt es die Form) – nie still
  // offen. Unlesbar heisst zu (nur ich), nicht offen.
  const viewers = body.viewers == null || body.viewers === '' ? null : numbersOf(body.viewers);
  return { kind, values, body, refs: numbersOf(body.refs), handgriff: h.id, compose, viewers };
}

/** Die Nummern aus `refs` (`[{object_id}]`, als Liste oder als JSON-Text wie in der Form) – ein
 *  Platzhalter `{"$handgriff": n}` ist noch keine und fällt weg. */
function numbersOf(refs: unknown): number[] {
  let list = refs;
  if (typeof list === 'string') {
    try { list = JSON.parse(list); } catch { return []; }   // kein JSON: keine Referenz – der Entwurf fragt
  }
  if (!Array.isArray(list)) return [];
  return list.map((r) => (r && typeof r === 'object' ? (r as { object_id?: unknown }).object_id : r))
    .filter((n): n is number => typeof n === 'number');
}

/**
 * **Was ein Handgriff im Feed auslösen kann** – an EINER Stelle (Feed-Seite bzw. `/erp/erfassen`)
 * gehalten, damit «Auf einen Blick» in jedem Verlauf dieselben Wege nimmt wie das «+»:
 *
 * - `openDraft` – «Entwurf öffnen»: der **bestehende** Anlege-Entwurf, vorausgefüllt; angelegt
 *   wird erst mit seiner Freigabe (kein zweiter Anlageweg), danach ist der Handgriff erledigt.
 *
 * Ausserhalb des Feeds (`null`) steht dieser Knopf nicht da.
 */
export interface CaptureActions {
  openDraft: (d: DraftFromHandgriff) => void;
  /** Den Auftrags-Entwurf mit Werten öffnen – «Starten» an einer Frist (E14); nur im Feed. */
  startOrder?: (values: Record<string, string>) => void;
}

export const CaptureContext = createContext<CaptureActions | null>(null);

export function useCapture(): CaptureActions | null {
  return useContext(CaptureContext);
}
