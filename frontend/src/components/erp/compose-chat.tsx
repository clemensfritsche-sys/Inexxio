'use client';

import { useEffect, useRef, useState } from 'react';
import { Loader2, Send } from 'lucide-react';
import { api } from '@/lib/api';
import { errorText, useAction } from '@/lib/use-action';
import { saveMachineDraft } from '@/lib/machine-draft';
import { notify } from '@/lib/notice';
import { LANGUAGES, LANGUAGE_OPTIONS, type Language } from '@/lib/languages';
import { Segmented, inputCls } from '@/components/erp/controls';

/** Was eine Runde dem Entwurf übergibt: das Papier und was dazu gehört. */
interface ComposedPaper {
  html: string;
  art: string;
  name: string;
  signers: { object_id: number; name: string }[];
  /** Nur bei einer Übersetzung: was beim Nachzählen nicht mit dem Original übereinstimmt. */
  differences: string[];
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
  /** Ein Arbeitszeugnis: wessen und welche Sorte – die Sorte wählt man über dem Gespräch
   *  (nur der Admin, `ComposeIn.reference`). */
  reference?: Reference;
  /** Risikobeurteilung oder Anleitung einer Maschine – die Mappe des Stücks liefert die Fakten. Das Gespräch bleibt in
   *  diesem Browser, bis das Papier in der Mappe ist (`lib/machine-draft`): es braucht oft mehr als eine Sitzung. */
  machine?: Machine;
  /** Die Sprache des Papiers – ohne sie sagt sie der Server (die der Person, an die es geht, sonst Deutsch). */
  language?: Language;
  /** Eine Übersetzung: die Nummer des Originals (`services/translating`) – die Sprache steht damit fest. */
  translate?: number;
}

type Machine = NonNullable<Parameters<typeof api.composeDocument>[5]>;

type Reference = NonNullable<Parameters<typeof api.composeDocument>[4]>;
type Sort = Reference['sort'];
const SORTS: { value: NonNullable<Sort>; label: string; tip: string }[] = [
  { value: 'full', label: 'Vollzeugnis', tip: 'Art und Dauer, Leistung und Verhalten (OR 330a Abs. 1).' },
  { value: 'interim', label: 'Zwischenzeugnis', tip: 'Während der Anstellung – auf Wunsch der Person.' },
  { value: 'confirmation', label: 'Arbeitsbestätigung', tip: 'Nur Art und Dauer (OR 330a Abs. 2).' },
];

/**
 * ►►► **Verfassen im Gespräch** – der Mensch sagt, was er braucht, die KI schreibt das Papier
 * in unserer Vorlage. ◄◄◄ Jede Runde schickt den Verlauf und den letzten Stand; das neue Papier
 * steht sofort links im Entwurf, Art und Name in ihren Feldern. Gespeichert wird nichts – ein
 * Dokument entsteht erst mit «Freigeben».
 */
export function ComposeChat({ seed, signers, refs, onPaper }: {
  seed?: ComposeSeed;
  /** Woran das Papier hängt – eine Person von aussen darin gibt die Sprache vor. */
  refs: number[];
  /** Wer im Feld «Unterschreiben» steht – das Feld ist der Meister; die KI weiss es. */
  signers: number[];
  onPaper: (paper: ComposedPaper) => void;
}) {
  const [turns, setTurns] = useState<Turn[]>(seed?.turns ?? []);
  const [text, setText] = useState('');
  const { busy, run } = useAction();
  const current = useRef<Paper>(seed?.current ?? null);
  const [sort, setSort] = useState<NonNullable<Sort>>(seed?.reference?.sort ?? 'full');
  const reference = seed?.reference ? { ...seed.reference, sort } : undefined;
  /** Gewählt gilt sie; sonst die, die der Server beim ersten Papier nahm – danach bleibt das Papier in seiner Sprache. */
  const picked = useRef<Language | undefined>(seed?.language);
  const [language, setLanguage] = useState<Language>(seed?.language ?? 'de');
  const key = signers.join(',');
  /** Welche Unterzeichner das Papier gerade trägt – nur eine Änderung im Feld setzt neu. */
  const shown = useRef(key);

  /** Eine Runde – ein Fehler ist eine Antwort im Gespräch, dort, wo die Antwort gestanden hätte. */
  const round = (next: Turn[], who: number[] | undefined = signers, talk = next.length > 0) => run(async () => {
    const r = await api.composeDocument(next.slice(-100), current.current, who, seed?.contract, reference, seed?.machine,
      { language: picked.current, refs, translate: seed?.translate });
    if (talk && (r.reply || next.length)) setTurns((t) => [...t, { who: 'ai', text: r.reply || '…' }]);
    if (r.paper && r.html) {
      current.current = r.paper as Paper;
      if (!seed?.contract && !seed?.reference) picked.current = r.language;
      setLanguage(r.language);
      shown.current = (r.signers ?? []).map((x) => x.object_id).join(',');
      if (seed?.machine && next.length
          && !saveMachineDraft(seed.machine, { turns: [...next, { who: 'ai', text: r.reply || '…' }], current: r.paper, language: r.language })) {
        notify('Dieser Browser kann den Entwurf nicht behalten. Bitte das Blatt offen lassen, bis das Papier freigegeben ist.');
      }
      onPaper({ html: r.html, art: r.art ?? '', name: r.name ?? '', signers: r.signers ?? [], differences: r.differences ?? [] });
    }
  }, (e) => setTurns((t) => [...t, { who: 'ai', text: errorText(e) }]));

  // Der Vorschlag: gleich setzen (fertiges Papier) bzw. schreiben (Gespräch) – einmal.
  const started = useRef(false);
  useEffect(() => {
    if (started.current || !seed || (!seed.turns.length && !seed.current)) return;
    started.current = true;
    // Ein Vorschlag: es gelten seine Unterzeichner, ohne sie die Nummern im Papier.
    // Ein Gespräch von vorhin (Maschine): das Papier steht schon, nichts neu schreiben.
    if (seed.current && seed.turns.at(-1)?.who === 'ai') void round([], seed.signers);
    else void round(seed.turns, seed.signers, true);
  }, [seed]); // eslint-disable-line react-hooks/exhaustive-deps

  // Ändert sich das Feld, setzt der Server das Papier neu – ohne KI, nur die Blöcke.
  useEffect(() => {
    if (shown.current === key || !current.current) return;
    shown.current = key;
    void round([]);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  // Eine andere Sorte des Zeugnisses: das Papier neu schreiben, sobald es eins gibt.
  const sorted = useRef(sort);
  useEffect(() => {
    if (sorted.current === sort) return;
    sorted.current = sort;
    if (turns.length) void round(turns, signers, false);
  }, [sort]); // eslint-disable-line react-hooks/exhaustive-deps

  /** Eine andere Sprache: gibt es das Papier schon, schreibt die KI es neu – ohne dass man es ihr sagen muss. */
  function speak(next: Language) {
    if (busy || next === language) return;
    picked.current = next;
    setLanguage(next);
    if (current.current) void ask(`Bitte das ganze Papier auf ${LANGUAGES[next]}.`);
  }

  async function say() {
    const said = text.trim();
    if (!said || busy) return;
    setText('');
    await ask(said);
  }

  async function ask(said: string) {
    const next: Turn[] = [...turns, { who: 'user', text: said }];
    setTurns(next);
    await round(next);
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 0 }}>
      {seed?.reference && (
        <Segmented value={sort} onChange={(v) => setSort(v as NonNullable<Sort>)}
          tip={SORTS.find((x) => x.value === sort)?.tip}
          options={SORTS.map(({ value, label }) => ({ value, label }))} />
      )}
      {!seed?.contract && !seed?.reference && !seed?.translate && (
        <div>
          <span className="erp-lab">Sprache des Papiers</span>
          <Segmented value={language} onChange={(v) => speak(v as Language)} options={LANGUAGE_OPTIONS}
            tip="Ohne Wahl die der Person, an die es geht, sonst Deutsch." />
        </div>
      )}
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
            borderRadius: 'var(--r)', padding: '8px 12px', fontSize: 13.5, lineHeight: 1.45, whiteSpace: 'pre-wrap',
            overflowWrap: 'anywhere' }}>{t.text}</div>
        ))}
        {busy && (
          <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5, color: 'var(--fg-3)' }}>
            <Loader2 size={14} className="animate-spin" /> {seed?.machine || seed?.translate ? 'Die KI schreibt, das dauert ein bis zwei Minuten …' : 'Die KI schreibt …'}
          </span>
        )}
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        <textarea className={inputCls} aria-label="Auftrag an die KI" value={text} rows={2} maxLength={4000}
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
