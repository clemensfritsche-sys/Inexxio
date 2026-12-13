'use client';

import { useState } from 'react';
import { Check, CreditCard, Loader2, X } from 'lucide-react';
import { TextArea } from '@/components/form/field';
import type { BelegNote as Note } from '@/types';
import css from './beleg.module.css';

const SPIN = <Loader2 size={18} className="animate-spin" />;

/** Ein Link des Servers (absolut, mit seiner Basis-URL) als Pfad dieser Domain. */
function localHref(link: string): string {
  try {
    const u = new URL(link, window.location.href);
    return u.pathname.endsWith('/dokument') ? `${u.pathname}${u.search}` : u.href;
  } catch {
    return link;
  }
}

/**
 * ►►► **Die eine Knopfreihe** (Senden U20, Entscheid 4) – zustimmen und ablehnen sind an jedem
 * Dokument derselbe Ablauf, nur das Wort wechselt: grün «Als Anna Keller annehmen» bzw. «…
 * unterschreiben», rot «Ablehnen». Ablehnen fragt einmal nach – mit Grund, wo der Server einen
 * verlangt (`reason`). ◄◄◄
 */
export function Consent({ verb, name, busy, reason, onAgree, onReject }: {
  /** Was Zustimmen hier heisst: «zahlungspflichtig annehmen», «unterschreiben». */
  verb: string;
  /** Wer zustimmt – steht auf dem Knopf. */
  name: string | null | undefined;
  busy: boolean;
  /** Ablehnen verlangt einen Grund. */
  reason?: boolean;
  onAgree: () => void;
  onReject: (reason: string) => void;
}) {
  const [asking, setAsking] = useState(false);
  const [why, setWhy] = useState('');
  if (asking) {
    return (
      <div className={css.acts}>
        {reason ? (
          <TextArea name="reason" value={why} onChange={setWhy} maxLength={300} rows={3}
            placeholder="Warum lehnen Sie ab?" aria-label="Grund"
            style={{ width: '100%', maxWidth: 460, padding: 12, borderRadius: 'var(--r-md)', border: '1px solid var(--border-2)', font: 'inherit' }} />
        ) : <p className={css.ask}>Möchten Sie wirklich ablehnen?</p>}
        <button type="button" className={`${css.btn} ${css.decline}`} disabled={busy || (reason && !why.trim())}
          onClick={() => onReject(why.trim())}>
          {busy ? SPIN : <X size={18} strokeWidth={2.25} />}Ja, ablehnen
        </button>
        <button type="button" className={`${css.btn} ${css.quiet}`} disabled={busy}
          onClick={() => setAsking(false)}>Zurück</button>
      </div>
    );
  }
  const word = name ? `Als ${name} ${verb}` : verb.charAt(0).toUpperCase() + verb.slice(1);
  return (
    <div className={css.acts}>
      <button type="button" className={`${css.btn} ${css.agree}`} disabled={busy} onClick={onAgree}>
        {busy ? SPIN : <Check size={18} strokeWidth={2.25} />}{word}
      </button>
      <button type="button" className={`${css.btn} ${css.decline}`} disabled={busy}
        onClick={() => setAsking(true)}>
        <X size={18} strokeWidth={2.25} />Ablehnen
      </button>
    </div>
  );
}

/** Mit Karte bezahlen – jeder mit dem Link. */
export function PayButton({ onPay }: { onPay: () => void }) {
  return (
    <div className={css.acts}>
      <button type="button" className={`${css.btn} ${css.main}`} onClick={onPay}>
        <CreditCard size={18} strokeWidth={2.25} />Mit Karte bezahlen
      </button>
    </div>
  );
}

/** Ein Satz statt einer Handlung – mit dem Weg zur aktuellen Fassung, wo es sie gibt. */
export function NoteBlock({ note }: { note: Note }) {
  return (
    <div className={css.note} role={note.kind === 'error' ? 'alert' : undefined}>
      <h2 className={css.noteTitle}>{note.title}</h2>
      <p className={css.noteText}>{note.text}</p>
      {note.link && (
        <a className={`${css.btn} ${css.main}`} href={localHref(note.link)}>Zur aktuellen Fassung</a>
      )}
    </div>
  );
}
