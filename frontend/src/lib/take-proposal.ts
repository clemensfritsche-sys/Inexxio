import { api, ApiError, notifyDataChanged } from '@/lib/api';
import type { Handgriff } from '@/types';

/**
 * **Genau einmal übernehmen – und die Wahrheit sagen, auch ohne Antwort.** Riss die Verbindung ab oder war er schon
 * übernommen, fragt es nach dem Vorschlag: steht er auf «erledigt», ist er übernommen. Sonst gilt die Abweisung. Ein zweites
 * Mal geht er nie von selbst hinaus.
 */
export async function taken(h: Handgriff): Promise<Handgriff> {
  try {
    return (await api.runHandgriff(h.id, h.rev ?? 0)).handgriff;
  } catch (e) {
    const unclear = e instanceof ApiError && (e.status === 0 || e.status === 409 || e.status >= 500);
    if (!unclear) throw e;
    // Weiss es auch das Nachsehen nicht, gilt der erste Satz («zuerst nachsehen …»).
    const now = await api.getHandgriff(h.id).catch(() => { throw e; });
    if (now.state !== 'done') throw e;
    notifyDataChanged(`/api/v1/erp/assistant/handgriffe/${h.id}/run`);
    return now;
  }
}
