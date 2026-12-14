'use client';

import { useEffect, useRef, useState } from 'react';
import { Loader2, Send } from 'lucide-react';
import { api } from '@/lib/api';
import { errorText, useAction } from '@/lib/use-action';
import { inputCls } from '@/components/erp/controls';

/** Was eine Runde dem Entwurf übergibt: das Papier und was dazu gehört. */
interface ComposedPaper {
  html: string;
  art: string;
  name: string;
  signers: { object_id: number; name: string }[];
}

type Turn = { who: 'user' | 'ai'; text: string };
type Paper = Parameters<typeof api.composeDocument>[1];

/** Ein Vorschlag «Verfassen» (aus dem «+» oder aus Claude): das Gespräch bisher und/oder das
 *  fertige Papier, dazu wer unterschreibt (`signers` – sonst die Nummern im Papier). Der Entwurf
 *  setzt es gleich – ein fertiges Papier ohne KI. */
export interface ComposeSeed {
  turns: Turn[]; current: Paper; signers?: number[];
  /** Ein Arbeitsvertrag: die Id der Anstellung – ihre Fakten und die Pflichtpunkte gehen in jede
   *  Runde (nur der Admin, `composing.employment_facts`). */
  contract?: number;
}

/**
 * ►►► **Verfassen im Gespräch** – der Mensch sagt, was er braucht, die KI schreibt das Papier
 * in unserer Vorlage. ◄◄◄ Jede Runde schickt den Verlauf und den letzten Stand; das neue Papier
 * steht sofort links im Entwurf, Art und Name in ihren Feldern. Gespeichert wird nichts – ein
 * Dokument entsteht erst mit «Freigeben».
 */
export function ComposeChat({ seed, signers, onPaper }: {
  seed?: ComposeSeed;
  /** Wer im Feld «Unterschreiben» steht – das Feld ist der Meister; die KI weiss es. */
  signers: number[];
  onPaper: (paper: ComposedPaper) => void;
}) {
  const [turns, setTurns] = useState<Turn[]>(seed?.turns ?? []);
  const [text, setText] = useState('');
  const { busy, run } = useAction();
  const current = useRef<Paper>(seed?.current ?? null);
  const key = signers.join(',');
  /** Welche Unterzeichner das Papier gerade trägt – nur eine Änderung im Feld setzt neu. */
  const shown = useRef(key);

  /** Eine Runde – ein Fehler ist eine Antwort im Gespräch, dort, wo die Antwort gestanden hätte. */
  const round = (next: Turn[], who: number[] | undefined = signers, talk = next.length > 0) => run(async () => {
    const r = await api.composeDocument(next, current.current, who, seed?.contract);
    if (talk && (r.reply || next.length)) setTurns((t) => [...t, { who: 'ai', text: r.reply || '…' }]);
    if (r.paper && r.html) {
      current.current = r.paper as Paper;
      shown.current = (r.signers ?? []).map((x) => x.object_id).join(',');
      onPaper({ html: r.html, art: r.art ?? '', name: r.name ?? '', signers: r.signers ?? [] });
    }
  }, (e) => setTurns((t) => [...t, { who: 'ai', text: errorText(e) }]));

  // Der Vorschlag: gleich setzen (fertiges Papier) bzw. schreiben (Gespräch) – einmal.
  const started = useRef(false);
  useEffect(() => {
    if (started.current || !seed || (!seed.turns.length && !seed.current)) return;
    started.current = true;
    // Ein Vorschlag: es gelten seine Unterzeichner, ohne sie die Nummern im Papier.
    void round(seed.turns, seed.signers, true);
  }, [seed]); // eslint-disable-line react-hooks/exhaustive-deps

  // Ändert sich das Feld, setzt der Server das Papier neu – ohne KI, nur die Blöcke.
  useEffect(() => {
    if (shown.current === key || !current.current) return;
    shown.current = key;
    void round([]);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  async function say() {
    const said = text.trim();
    if (!said || busy) return;
    const next: Turn[] = [...turns, { who: 'user', text: said }];
    setTurns(next);
    setText('');
    await round(next);
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 0 }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {turns.length === 0 && (
          <span style={{ fontSize: 13, color: 'var(--fg-3)', lineHeight: 1.5 }}>
            Was soll es werden? Zum Beispiel: «Wartungsvertrag für den Heukran der Muster AG, jährlich,
            CHF 1’200.» Wer unterschreibt, steht im Feld «Unterschreiben».
          </span>
        )}
        {turns.map((t, i) => (
          <div key={i} style={{ alignSelf: t.who === 'user' ? 'flex-end' : 'flex-start', maxWidth: '88%',
            background: t.who === 'user' ? 'var(--accent-soft)' : 'var(--bg-3)', color: 'var(--fg-1)',
            borderRadius: 12, padding: '8px 12px', fontSize: 13.5, lineHeight: 1.45, whiteSpace: 'pre-wrap',
            overflowWrap: 'anywhere' }}>{t.text}</div>
        ))}
        {busy && (
          <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5, color: 'var(--fg-3)' }}>
            <Loader2 size={14} className="animate-spin" /> Die KI schreibt …
          </span>
        )}
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        <textarea className={inputCls} value={text} rows={2} maxLength={4000}
          placeholder={turns.length ? 'Was soll anders sein?' : 'Beschreiben Sie das Dokument'}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void say(); } }}
          style={{ flex: 1, resize: 'vertical', minHeight: 44 }} />
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !text.trim()}
          onClick={() => void say()} aria-label="Senden" style={{ height: 44, flex: 'none' }}>
          <Send size={15} />
        </button>
      </div>
    </div>
  );
}
