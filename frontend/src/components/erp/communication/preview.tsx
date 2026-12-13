'use client';

import { createPortal } from 'react-dom';
import type { PaperOut } from '@/types';
import { useDialog } from '@/lib/use-dialog';
import { DocumentPaper } from '@/components/erp/document-detail';

/**
 * ►►► **Die Vorschau einer Mail** (Entscheid 12, Senden U20): genau die Mail, die hinausginge –
 * vom Server gebaut (`POST /erp/messages/preview`, dieselbe Anlage, zurückgerollt). Gibt die Mail
 * ein Papier eines Belegs aus, steht es darunter, wie es hinter dem Knopf liegt. ◄◄◄
 *
 * Ein kurzer Blick, kein Arbeitsplatz: ein Pop-up wie die Anmeldung (Inhaber 13.12.2026) – die
 * Seite dahinter leicht verschwommen, Klick daneben oder `Esc` schliesst. Die Karte ist weiss
 * (kein Glas im ERP); am `body`, damit kein Vorfahr sie beschneidet.
 */
export function MailPreview({ html, papers, onClose }: {
  html: string; papers: PaperOut[]; onClose: () => void;
}) {
  const dialog = useDialog(onClose, { focus: 'self' });
  return createPortal(
    <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} tabIndex={-1}
      className="ix-login-scrim ix-scrim-blur" role="dialog" aria-modal="true" aria-label="Vorschau der Mail"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="ix-preview-card" style={{ maxWidth: papers.length ? 860 : 680 }}>
        <iframe title="Vorschau der Mail" srcDoc={html} sandbox=""
          style={{ display: 'block', width: '100%', height: 'min(720px, calc(100dvh - 64px))',
            border: 0, borderRadius: 8, background: 'var(--bg-1)' }} />
        {papers.map((p, i) => (
          <DocumentPaper key={i} url={null} mime="text/html" html={p.html} />
        ))}
      </div>
    </div>,
    document.body,
  );
}
