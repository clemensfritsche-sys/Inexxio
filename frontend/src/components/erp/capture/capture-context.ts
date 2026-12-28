'use client';

import { createContext, useContext } from 'react';
import type { Handgriff } from '@/types';
import type { Creatable } from '@/components/erp/feed-panel';
import { languageOf } from '@/lib/languages';
import type { ComposeSeed } from '@/components/erp/compose-chat';
import { leftOver, lockOf, numbersOf, plain, proposalOf, type Proposal } from '@/lib/proposal';

/** Ein Entwurf, den ein Handgriff öffnet – die Werte vorausgefüllt, `handgriff` wird erledigt,
 *  sobald der Entwurf freigegeben ist. */
export interface DraftFromHandgriff {
  kind: 'user' | 'organization' | 'document' | 'template' | 'order' | 'article';
  /** Die einfachen Werte als Text (Felder des Entwurfs). */
  values: Record<string, string>;
  /** **Der ganze Vorschlag** – Werte und Worte; daraus nennt jeder Entwurf, was er nicht übernimmt. */
  proposal: Proposal;
  /** Was der Entwurf eines Dokuments nicht zeigen kann – die übrigen sagen es selbst (`leftOver`). */
  lost: string[];
  /** Die Datensätze, an denen ein Dokument hängen soll (`refs`). */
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
  // Die einfachen Werte als Text für die Felder; Listen liest der Entwurf aus dem ganzen Vorschlag.
  const values = Object.fromEntries(Object.entries(body)
    .filter(([, v]) => typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean')
    .map(([k, v]) => [k, String(v)]));
  const compose = h.path === COMPOSE ? {
    turns: turnsOf(body),
    current: (body.current && typeof body.current === 'object' ? body.current : null) as ComposeSeed['current'],
    ...(Array.isArray(body.signers) ? { signers: numbersOf(body.signers) } : {}),
    language: languageOf(body.language),
    ...(typeof body.translate === 'number' ? { translate: body.translate } : {}),
  } : undefined;
  // Das Schloss wie die Referenzen: als Liste oder als JSON-Text (so nimmt es die Form) – nie still offen (`lockOf`).
  const refs = numbersOf(body.refs);
  const proposal = proposalOf(h);
  const lost = kind === 'document' ? leftOver(proposal, h.path === COMPOSE ? COMPOSED : FILED) : [];
  // Eine Referenz, die noch keine Nummer ist, fiele sonst still weg.
  if (kind === 'document' && listed(body.refs) > refs.length) lost.push(`Hängt an: ${plain(body.refs)}`);
  return { kind, values, proposal, refs, handgriff: h.id, compose, viewers: lockOf(body.viewers), lost };
}

/** Das Gespräch eines Vorschlags; eine Übersetzung ohne Worte beginnt mit dem Auftrag, zu übersetzen. */
function turnsOf(body: Record<string, unknown>): ComposeSeed['turns'] {
  if (Array.isArray(body.turns) && body.turns.length) return body.turns as ComposeSeed['turns'];
  return body.translate && !body.current ? [{ who: 'user', text: 'Bitte übersetzen.' }] : [];
}

/** Was der Dokument-Entwurf zeigt – mit Datei bzw. verfasst. (`source` ist nur, woher die Datei kommt.) */
const FILED = ['file', 'art', 'name', 'refs', 'viewers', 'source', 'valid_until'];
const COMPOSED = [...FILED, 'turns', 'current', 'signers', 'language', 'translate'];

function listed(raw: unknown): number {
  let list = raw;
  if (typeof list === 'string' && list) { try { list = JSON.parse(list); } catch { return 1; } }
  return Array.isArray(list) ? list.length : 0;
}

/**
 * **Was ein Handgriff im Feed auslösen kann** – an EINER Stelle (Feed-Seite bzw. `/erp/erfassen`)
 * gehalten, damit ein Vorschlag an jedem Datensatz dieselben Wege nimmt wie das «+»:
 *
 * - `openDraft` – «Entwurf öffnen»: der **bestehende** Anlege-Entwurf, vorausgefüllt; angelegt
 *   wird erst mit seiner Freigabe (kein zweiter Anlageweg), danach ist der Handgriff erledigt.
 *
 * Ausserhalb des Feeds (`null`) steht dieser Knopf nicht da.
 */
export interface CaptureActions {
  openDraft: (d: DraftFromHandgriff) => void;
  /** Den Auftrags-Entwurf mit Werten öffnen – «Starten» an einer Frist (E14); nur im Feed.
   *  Mit `lines` kommen Positionen mit – «Offerte erstellen» an einer Anfrage der Website. */
  startOrder?: (values: Record<string, string>, lines?: Record<string, unknown>[]) => void;
}

export const CaptureContext = createContext<CaptureActions | null>(null);

export function useCapture(): CaptureActions | null {
  return useContext(CaptureContext);
}
