'use client';

import { Scale } from 'lucide-react';
import { useState } from 'react';
import { api } from '@/lib/api';
import { useDocumentsOf } from '@/lib/queries';
import { day } from '@/lib/when';
import { Card } from '@/components/erp/detail-frame';
import { DocumentField } from '@/components/erp/document-field';
import { ErrorText } from '@/components/erp/hints';

/** Die zwei Rechtstexte einer Gesellschaft – Art, Pflichtfeld, Wort. */
const TEXTS = [
  { kind: 'agb', field: 'company.agb', label: 'AGB' },
  { kind: 'datenschutz', field: 'company.privacy', label: 'Datenschutz' },
] as const;

/**
 * ►►► **AGB und Datenschutz – zwei Pflichtfelder der eigenen Gesellschaft.** ◄◄◄
 *
 * Je ein Dokument (Regel 6: änderbar, nie leer). Jede Offerte nennt die AGB ihrer Gesellschaft; die Website zeigt die AGB der Gesellschaft zum Land des Besuchers,
 * den Datenschutz des Betreibers. Ist ein Feld leer, bietet die Karte die Vorlage an – ein
 * Mensch entscheidet, angelegt wird nie von selbst. Gilt eine neuere Vorlage oder ist das Dokument
 * ein eigenes (`updates`, vom Server `legal.offered`), steht derselbe Knopf mit ihrem Datum da. Setzen darf nur der Admin.
 */
export function LegalTexts({ company, isAdmin, updates }: { company: number; isAdmin: boolean; updates: Record<string, string> }) {
  // Nachgeladen nach jeder Änderung an Dokumenten (`lib/feed.TOUCHES`) – auch nach «Aus
  // Vorlage» und nach dem Setzen eines Feldes.
  const docs = useDocumentsOf(company).data ?? [];
  const [error, setError] = useState('');

  async function fromTemplate(kind: 'agb' | 'datenschutz') {
    setError('');
    try { await api.legalFromTemplate(company, kind); } catch (e) { setError((e as Error).message); }
  }

  return (
    <Card title="Rechtstexte" icon={Scale} todo={{ part: 'dokumente', objectId: company }}
      info="Jede Offerte dieser Gesellschaft nennt die AGB, die Website zeigt sie in ihren Ländern; der Datenschutz des Betreibers gilt für die Website.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        {TEXTS.map((t) => {
          const value = docs.find((d) => (d.fields ?? []).includes(t.field))?.object_id ?? null;
          const newer = updates[t.kind];
          return (
            <div key={t.kind} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <DocumentField value={value} label={t.label} field={t.label} required={false} disabled={!isAdmin}
                target={{ object_id: company, part: null, field: t.field, extra: {}, label: 'Gesellschaft', lock: t.label }}
                seed={{ art: t.label }}
                />
              {isAdmin && (!value || newer) && (
                <button type="button" onClick={() => void fromTemplate(t.kind)}
                  style={{ alignSelf: 'flex-start', background: 'none', border: 'none', padding: 0, cursor: 'pointer',
                           fontSize: 12.5, color: 'var(--accent-ink)' }}>
                  {newer ? `Vorlage vom ${day(newer)} übernehmen` : 'Aus Vorlage übernehmen'}
                </button>
              )}
            </div>
          );
        })}
        {error && <ErrorText msg={error} />}
      </div>
    </Card>
  );
}
