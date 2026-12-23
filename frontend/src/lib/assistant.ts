'use client';

import { createContext, useContext } from 'react';
import { QueryClient, useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { tell } from '@/lib/notice';
import { qk } from '@/lib/queries';
import type { Pinned, Talk } from '@/types';

/**
 * ►►► **Der Assistent – gelesen an EINER Stelle** (Projektakte, Phase 5). ◄◄◄
 *
 * Gespräche (`qk.talks`) und die Vorschläge an einem Datensatz (`qk.pins`)
 * sind Queries wie alles im ERP; was ein Handgriff ändert, lädt `lib/feed` nach (ein Handgriff
 * kann alles, was das ERP kann). **Nur im ERP**: der Assistent ist Sache des Personals – ausserhalb
 * gibt es keinen `AssistantClient`, und nichts fragt.
 */
export const AssistantClient = createContext<QueryClient | null>(null);

/** Ein Client, der nie fragt – nur damit `useQuery` ausserhalb des ERP etwas hat. */
let idle: QueryClient | null = null;
const idleClient = () => (idle ??= new QueryClient());

/** Meine Gespräche – die offenen, dann die der letzten Tage. */
export function useTalks() {
  const client = useContext(AssistantClient);
  return useQuery<Talk[]>({
    queryKey: qk.talks(),
    queryFn: ({ signal }) => api.talks({ signal }),
    enabled: !!client,
    meta: { what: 'Gespräche' },
  }, client ?? idleClient());
}

/** ►► **Die Zahl am «+»** – meine offenen Gespräche; die übrigen der letzten Tage zählen nicht. ◄◄ */
export function useUnfinished(): { count: number } {
  return { count: (useTalks().data ?? []).filter((t) => t.open).length };
}

/** ►► **Meine offenen Vorschläge an diesem Datensatz.** ◄◄ */
export function usePinned(objectId: number) {
  const client = useContext(AssistantClient);
  return useQuery<Pinned>({
    queryKey: qk.pins(objectId),
    queryFn: ({ signal }) => api.pins(objectId, { signal }),
    enabled: !!client,
    meta: { what: 'Vorschläge' },
  }, client ?? idleClient());
}

/** Ein Gespräch – gelesen, solange es offen ist. */
export function useTalk(id: number | null) {
  const client = useContext(AssistantClient);
  return useQuery<Talk>({
    queryKey: qk.talk(id ?? 0),
    queryFn: ({ signal }) => api.talk(id!, { signal }),
    enabled: !!client && !!id,
    meta: { what: 'Gespräch' },
  }, client ?? idleClient());
}

/** **Von Hand erledigt** – der Entwurf, die Mail oder das Formular ist gespeichert; `result` = was entstand. */
export const settleProposal = (handgriff: number, result: number | null = null) =>
  void api.handgriffDone(handgriff, result).catch(tell(`Vorschlag ${handgriff}`, 'Nicht als erledigt vermerkt'));
