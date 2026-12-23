'use client';

import { useState } from 'react';
import { StickyNote } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { TextArea } from '@/components/form/field';
import { ErrorText } from '@/components/erp/hints';

/** Was getippt, aber noch nicht gespeichert ist – je Datensatz, solange das ERP offen ist: wer kurz woanders
 *  nachsieht, findet seinen Text wieder. */
const typed = new Map<number, string>();

/**
 * ►►► **Eine Notiz an diesem Datensatz – ein Feld, ein Knopf.** ◄◄◄ Unter dem Verlauf jedes Datensatzes, der keine
 * Eingabe hat (alles ausser der Person). Kein Betreff, keine Empfänger: sie geht nie hinaus und wartet auf nichts.
 * Enter ist eine neue Zeile, Ctrl+Enter speichert.
 */
export function NoteLine({ objectId }: { objectId: number }) {
  const [text, setText] = useState(() => typed.get(objectId) ?? '');
  const { busy, error, run } = useAction('Die Notiz wurde nicht gespeichert.');
  const write = (v: string) => { setText(v); if (v) typed.set(objectId, v); else typed.delete(objectId); };
  const save = () => {
    const body = text.trim();
    if (!body || busy) return;
    void run(() => api.createMessage({ channel: 'note', about: [objectId], body, incoming: false, delivery: 'mail' }))
      // Was währenddessen weitergetippt wurde, bleibt stehen.
      .then((done) => { if (done) { typed.delete(objectId); setText((now) => (now.trim() === body ? '' : now)); } });
  };
  return (
    <form className="erp-note" onSubmit={(e) => { e.preventDefault(); save(); }}
      onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); save(); } }}>
      <div className="erp-note-field">
        <StickyNote size={15} aria-hidden style={{ flex: 'none', color: 'var(--fg-3)', marginTop: 3 }} />
        <TextArea name="note" value={text} onChange={write} rows={1} maxLength={20000}
          aria-label="Notiz" placeholder="Notiz, nur intern" />
        {text.trim() && <button type="submit" disabled={busy}>Speichern</button>}
      </div>
      {error && <ErrorText msg={error} />}
    </form>
  );
}
