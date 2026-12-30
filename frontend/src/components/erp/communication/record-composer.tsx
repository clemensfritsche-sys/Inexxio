'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { MESSAGES_CHANGED } from '@/lib/feed';
import { qk } from '@/lib/queries';
import { useMe } from '@/lib/use-me';
import { Composer } from '@/components/erp/communication/composer';
import type { Sending } from '@/components/erp/communication/timeline';

/**
 * ►►► **Die Eingabe an einem Datensatz, der kein Mensch ist** (Artikel, Auftrag, Firma, Stück, Dokument …). ◄◄◄ Dieselbe
 * wie an der Person (`composer`), nur intern: eine Notiz, eine Frage an jemanden im Haus, eine Erinnerung. Auch der
 * Vorschlag einer Notiz öffnet hier (U125).
 */
export function RecordComposer({ objectId, name, onSending }: {
  objectId: number; name: string; onSending: (s: Sending | null) => void;
}) {
  const me = useMe();
  const channels = useQuery({ queryKey: qk.senders(), queryFn: ({ signal }) => api.messageChannels({ signal }), meta: { what: 'Absender' } }).data;
  // Der Platz ist da, bevor die Eingabe geladen ist – darunter rutscht nichts.
  if (!me || !channels) return <div style={{ height: 52 }} />;
  return <Composer record person={{ object_id: objectId, name }} me={me} channels={channels} onSending={onSending}
    onSent={() => window.dispatchEvent(new Event(MESSAGES_CHANGED))} />;
}
