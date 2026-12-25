'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';

/** **Wer angemeldet ist** – Nummer und Name, aus dem einen Profil (`['me']`); `null`, bis es da ist. */
export function useMe(): { object_id: number; name: string } | null {
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.getMe(), staleTime: Infinity, meta: { what: 'Profil' } }).data;
  return me?.object_id ? { object_id: me.object_id, name: [me.first_name, me.last_name].filter(Boolean).join(' ') } : null;
}
