'use client';

import type { PaperOut } from '@/types';
import { DetailBody, DETAIL_PANE } from '@/components/erp/detail-frame';
import { Sheet } from '@/components/erp/document-draft';
import { DocumentPaper } from '@/components/erp/document-detail';

/**
 * ►►► **Die Vorschau einer Mail** (Entscheid 12, Senden U20): genau die Mail, die hinausginge –
 * vom Server gebaut (`POST /erp/messages/preview`, dieselbe Anlage, zurückgerollt). Gibt die Mail
 * ein Papier eines Belegs aus, steht es darunter, wie es hinter dem Knopf liegt. ◄◄◄
 */
export function MailPreview({ html, papers, onClose }: {
  html: string; papers: PaperOut[]; onClose: () => void;
}) {
  return (
    <Sheet label="Vorschau der Mail" onClose={onClose}>
      <div style={DETAIL_PANE}>
        <DetailBody gap={18}>
          <iframe title="Vorschau der Mail" srcDoc={html} sandbox=""
            style={{ width: '100%', height: 720, border: '1px solid var(--border-1)',
              borderRadius: 8, background: 'var(--bg-1)' }} />
          {papers.map((p, i) => (
            <DocumentPaper key={i} url={null} mime="text/html" html={p.html} />
          ))}
        </DetailBody>
      </div>
    </Sheet>
  );
}
