'use client';

import { createContext, useContext, useState } from 'react';
import { QueryClient, useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { tell } from '@/lib/notice';
import type { Pinned, Recording, Talk } from '@/types';

/**
 * ►►► **Der Assistent – gelesen an EINER Stelle** (Projektakte, Phase 5). ◄◄◄
 *
 * Gespräche (`qk.openTalks`), Aufnahmen (`qk.openRecordings`) und das Angeheftete (`qk.pins`)
 * sind Queries wie alles im ERP; was ein Handgriff ändert, lädt `lib/feed` nach (ein Handgriff
 * kann alles, was das ERP kann). **Nur im ERP**: der Assistent ist Sache des Personals – ausserhalb
 * gibt es keinen `AssistantClient`, und nichts fragt.
 */
export const AssistantClient = createContext<QueryClient | null>(null);

/** Ein Client, der nie fragt – nur damit `useQuery` ausserhalb des ERP etwas hat. */
let idle: QueryClient | null = null;
const idleClient = () => (idle ??= new QueryClient());

/** Meine offenen Gespräche – die neuesten zuerst. */
export function useOpenTalks() {
  const client = useContext(AssistantClient);
  return useQuery<Talk[]>({
    queryKey: qk.openTalks(),
    queryFn: ({ signal }) => api.openTalks({ signal }),
    enabled: !!client,
    meta: { what: 'Gespräche' },
  }, client ?? idleClient());
}

/** Meine Aufnahmen, die noch nicht fertig sind (wird abgeschrieben, gescheitert). */
export function useOpenRecordings() {
  const client = useContext(AssistantClient);
  return useQuery<Recording[]>({
    queryKey: qk.openRecordings(),
    queryFn: ({ signal }) => api.openRecordings({ signal }),
    enabled: !!client,
    meta: { what: 'Aufnahmen' },
  }, client ?? idleClient());
}

/**
 * ►►► **Die Zahl am «+»** – meine offenen Gespräche und Aufnahmen, die nicht abgeschrieben werden
 * konnten. Eine Aufnahme, die gerade abgeschrieben wird oder deren Text in der Eingabe wartet, ist
 * kein Gespräch – sie zählt nicht. Dieselben Listen wie «Offene Gespräche» im «+» – EINE Quelle; an
 * der Person zählt es nicht (`services/todo`). ◄◄◄
 */
export function useUnfinished(): { count: number } {
  const talks = useOpenTalks().data ?? [];
  const failed = (useOpenRecordings().data ?? []).filter((r) => r.state === 'failed');
  return { count: talks.length + failed.length };
}

/**
 * ►►► **Auf einen Blick** – die offenen Vorschläge kommen sofort; das **Wissen nur auf Bedarf**:
 * erst `ask` fragt die KI, und auch dann nur, wenn sich am Datensatz seither etwas geändert hat
 * (sonst bleibt der letzte Stand – kein Aufruf, keine Kosten, `services/pins`). ◄◄◄
 */
export function usePinned(objectId: number) {
  const client = useContext(AssistantClient);
  const query = useQuery<Pinned>({
    queryKey: qk.pins(objectId),
    queryFn: ({ signal }) => api.pins(objectId, { signal }),
    enabled: !!client,
    meta: { what: 'Angeheftetes' },
  }, client ?? idleClient());
  const [choosing, setChoosing] = useState(false);
  function ask() {
    if (!client || choosing) return;
    setChoosing(true);
    api.refreshPins(objectId).then((next) => client.setQueryData(qk.pins(objectId), next),
      tell('Angeheftetes', 'Nicht neu gewählt')).finally(() => setChoosing(false));
  }
  return { ...query, choosing, ask };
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
