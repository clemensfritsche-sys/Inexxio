'use client';

import { LayoutDashboard, Link2, LockKeyhole, PenLine, Trash2 } from 'lucide-react';
import { documentStatus } from '@/lib/record-status';
import { TONE } from '@/lib/status-tone';
import { day, today, when } from '@/lib/when';
import { joined } from '@/lib/words';
import type { DocumentDetail } from '@/types';
import { Card, TileRow } from '@/components/erp/detail-frame';
import { StatusBadge } from '@/components/erp/fields';
import { Jump } from '@/components/erp/overview-ui';
import { LANGUAGES, type Language } from '@/lib/languages';

/**
 * ►►► **Der Überblick eines Dokuments** – die eine schwarze Kachel. ◄◄◄ Gross der Zustand als Wort, darunter Art und wer es wann
 * freigab, dann nur, was dieses Dokument wirklich hat: Frist, Etikett eines Moduls, woran es hängt, Unterschriften, Schloss.
 * Nur Auskunft: ein Klick springt.
 */
export function DocumentOverview({ doc }: { doc: DocumentDetail }) {
  const deleted = !!doc.deleted_at;
  const signers = deleted ? [] : doc.signers ?? [];
  const refs = deleted ? 0 : doc.refs?.length ?? 0;
  const seen = deleted ? 0 : doc.viewers?.length ?? 0;
  const over = !!doc.valid_until && doc.valid_until < today();
  return (
    <Card title="Überblick" icon={LayoutDashboard} jump dark>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        <span className="erp-mid" style={{ whiteSpace: 'normal' }}>{documentStatus(doc).label}</span>
        <span className="erp-lab">{joined([doc.art, doc.pages ? `${doc.pages} ${doc.pages === 1 ? 'Seite' : 'Seiten'}` : null,
          doc.language && doc.language !== 'de' ? LANGUAGES[doc.language as Language] : null])}</span>
        <span className="erp-lab">{doc.status === 'freigegeben' ? '' : 'Freigegeben '}{when(doc.created_at)}{doc.created_by ? ` von ${doc.created_by}` : ''}</span>
        {doc.valid_until && !deleted && (
          <span className="erp-lab">{over ? 'Abgelaufen am' : 'Gültig bis'} {day(doc.valid_until)}</span>)}
      </div>
      {/* Was ein Modul über das Dokument sagt («gebucht | Journal 17») – ein Etikett, keine Handlung. */}
      {doc.stamp && (
        <span style={{ justifySelf: 'start', maxWidth: '100%' }}>
          <StatusBadge size={12} cfg={{ label: doc.stamp, ...(doc.stamp.startsWith('gebucht') ? TONE.done : TONE.pending) }} />
        </span>
      )}
      {refs + signers.length + seen > 0 && (
        <div className="erp-goes">
          {signers.length > 0 && <Jump icon={PenLine} to="unterschriften" word="unterschrieben"
            value={`${signers.filter((s) => s.state === 'signed').length}/${signers.length}`} />}
          {refs > 0 && <Jump icon={Link2} to="referenz" value={String(refs)} word={refs === 1 ? 'Referenz' : 'Referenzen'} />}
          {seen > 0 && <Jump icon={LockKeyhole} to="vertraulich" value={String(seen)} word={seen === 1 ? 'Person sieht es' : 'Personen sehen es'} />}
        </div>
      )}
    </Card>
  );
}

/** **Gelöscht**: der Datensatz bleibt mit Art und Name, der Inhalt ist weg – wer, wann, warum. */
export function DocumentDeleted({ doc }: { doc: DocumentDetail }) {
  return (
    <TileRow cols="5-7">
      <DocumentOverview doc={doc} />
      <Card title="Inhalt gelöscht" icon={Trash2} dashed>
        <span style={{ fontSize: 14, color: 'var(--fg-1)', overflowWrap: 'anywhere' }}>«{doc.delete_reason}»</span>
        <span className="erp-lab">{when(doc.deleted_at)}{doc.deleted_by ? ` von ${doc.deleted_by}` : ''}</span>
      </Card>
    </TileRow>
  );
}
