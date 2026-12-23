'use client';

import { useState } from 'react';
import { createPortal } from 'react-dom';
import { useDialog } from '@/lib/use-dialog';
import { Paper } from '@/components/beleg/paper';

/**
 * ►►► **Die Vorschau einer Mail** (Entscheid 12, Senden U20): genau die Mail, die hinausginge –
 * vom Server gebaut (`POST /erp/messages/preview`, dieselbe Anlage, zurückgerollt). ◄◄◄
 *
 * Ein kurzer Blick, kein Arbeitsplatz: ein Pop-up wie die Anmeldung (Inhaber 13.12.2026) – die
 * Seite dahinter leicht verschwommen, Klick daneben oder `Esc` schliesst; am `body`, damit kein
 * Vorfahr sie beschneidet. **Kein Kasten im Kasten** (Inhaber 13.12.2026): die Mail selbst IST das
 * Pop-up – kein weisser Rahmen darum, Ecke wie jeder Dialog, so hoch wie die Mail (höchstens
 * das Fenster). Messen darf die Seite das nur, weil das Fenster derselben Herkunft ist
 * (`allow-same-origin`); Skripte laufen darin nie (kein `allow-scripts`).
 *
 * **Stellt die Mail Papiere** (Rechnung, Offerte, Gutschrift, Storno …; «Freigeben und senden»), stehen sie darunter – ohne
 * Nummer, die vergibt erst die Freigabe (`papers`, `POST …/invoice/preview` …). Dann ist die Mail so
 * hoch wie sie selbst, und das Fenster scrollt über beide.
 */
export function MailPreview({ html, papers = [], onClose }: {
  html: string; papers?: string[]; onClose: () => void;
}) {
  const paper = papers.length > 0;
  const dialog = useDialog(onClose, { focus: 'self' });
  const [height, setHeight] = useState<number | null>(null);
  const fit = (frame: HTMLIFrameElement) => {
    const doc = frame.contentDocument?.documentElement;
    if (!doc) return;
    // Gemessen bei Höhe 0: sonst ist die Höhe nie kleiner als das Fenster selbst.
    const before = frame.style.height;
    frame.style.height = '0px';
    const content = doc.scrollHeight;
    frame.style.height = before;
    setHeight(content);
  };
  return createPortal(
    <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} tabIndex={-1}
      className="ix-login-scrim ix-scrim-blur" role="dialog" aria-modal="true" aria-label="Vorschau der Mail"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="ix-preview-card" style={{ maxWidth: paper ? 860 : 680 }}>
        <iframe title="Vorschau der Mail" srcDoc={html} sandbox="allow-same-origin"
          onLoad={(e) => fit(e.currentTarget)}
          style={{ display: 'block', width: '100%', border: 0, borderRadius: 'var(--r)',
            height: paper ? (height ? `${height}px` : '720px')
              : height ? `min(${height}px, calc(100dvh - 32px))` : 'min(720px, calc(100dvh - 32px))',
            boxShadow: '0 24px 64px rgba(10, 10, 11, 0.18)' }} />
        {papers.map((p, n) => (
          <div key={n} style={{ borderRadius: 'var(--r)', background: 'var(--bg-2)', overflow: 'hidden' }}>
            <Paper html={p} label="Vorschau des Papiers" printable={false} />
          </div>
        ))}
      </div>
    </div>,
    document.body,
  );
}
