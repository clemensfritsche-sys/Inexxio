'use client';

import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useQueryClient } from '@tanstack/react-query';
import { AlertCircle, ArrowLeft, ArrowUp, Camera, Check, ChevronRight, FileText, Loader2, MessageSquare, Mic, MapPin, Square, X } from 'lucide-react';
import { jumpTo } from '@/lib/jump';
import { api, ApiError } from '@/lib/api';
import { notify, tell } from '@/lib/notice';
import { when } from '@/lib/when';
import { qk } from '@/lib/queries';
import { TYPE_META } from '@/lib/erp-record';
import { useTalk, useTalks } from '@/lib/assistant';
import { canRecord, type Dictated } from '@/lib/use-dictation';
import { instead, join, under } from '@/lib/dictation';
import { AUDIO_ENDINGS, AUDIO_MAX_MB } from '@/lib/vocab';
import { PIN_UI, describePlace, pickPlace } from '@/lib/pin-point';
import { ObjId } from '@/components/erp/obj-id';
import { TextArea } from '@/components/form/field';
import { HandgriffCard } from '@/components/erp/capture/handgriff-card';
import { DictationBar } from '@/components/erp/capture/dictation-bar';
import { Markdown } from '@/components/erp/capture/markdown';
import { DocScanner } from '@/components/scan/doc-scanner';
import { EMPTY_DRAFT, loadDraft, saveDraft, type Draft } from '@/lib/draft';
import type { Creatable } from '@/components/erp/feed-panel';
import type { ErpRecordType, Talk, TalkFile } from '@/types';
import { errorText } from '@/lib/use-action';
import { useDialog } from '@/lib/use-dialog';
import { PullBar } from '@/components/erp/ui/wave-sheet';
import { SEP } from '@/lib/words';

/** Der Datensatz, der beim Sagen offen ist – der erste Hinweis für die KI (nur seine Nummer). */
export interface CaptureHint { objectId: number; label: string }

/** Wo die Stecknadel zeigt: im eigenen Fenster (ERP) oder im Fenster dahinter (Website). */
export interface PinHost { doc: Document; win: Window; hide: () => void; show: () => void }

/** Neu anlegen – dieselben Wege wie bisher, in den Farben des Feeds. */
const CREATE: { type: Creatable; record: ErpRecordType; label: string }[] = [
  { type: 'order', record: 'order', label: 'Auftrag' },
  { type: 'person', record: 'user', label: 'Person' },
  { type: 'company', record: 'organization', label: 'Firma' },
  { type: 'document', record: 'document', label: 'Dokument' },
  { type: 'template', record: 'template', label: 'Vorlage' },
  { type: 'article', record: 'article', label: 'Artikel' },
];

/** Was das «+» gerade tut – EIN Zustand: bereit · jemand diktiert · die KI antwortet. */
type Phase =
  | { k: 'idle' }
  | { k: 'dictating' }
  | { k: 'working'; steps?: string[]; said?: string };

/**
 * ►►► **«+» = der Assistent – EIN Gespräch, wie das Eingabefeld bei Claude.** ◄◄◄
 * (Projektakte, Phase 5 §7.8)
 *
 * Die Eingabe: schreiben (Enter = ab, Umschalt+Enter = neue Zeile), 📷 Scannen (der Dokumentscanner; mehrere Seiten werden ein PDF) und 📄 Datei (auch
 * einfügen mit Ctrl+V oder hineinziehen; sie kommen **ins Gespräch** – die KI liest sie und bereitet
 * das Dokument vor; eine **Tondatei** wird abgeschrieben, ihr Text kommt ins Feld), 📌 Stecknadel (Rückmeldung zur
 * Software, als Chip im Feld), 🎤 Diktieren – **der Text erscheint im Feld, während man spricht**; danach ergänzen und
 * senden, oder ✕: nichts davon bleibt. **Vor dem Senden
 * gibt es kein Gespräch** – was im Feld steht, ist der Entwurf (`lib/draft`, bleibt beim Schliessen).
 * Darüber das Gespräch: was ich sagte, was die KI antwortet (live, Wort für Wort, mit Markdown), und
 * ihre **Vorschläge** als Karten – Öffnen, ✕. Während sie antwortet, ist ➤ der Stopp. «←» führt zur
 * Übersicht: die offenen und die letzten Gespräche und «Neu anlegen».
 *
 * Schliessen (daneben tippen, Esc) geht immer, **ausser solange eine Aufnahme noch nicht Text ist**. Antwortet die KI
 * erst nach dem Schliessen, meldet es sich.
 */
export function CaptureSheet({ hint, onClose, onCreate, host, onNeeds }: {
  hint: CaptureHint | null;
  onClose: () => void;
  onCreate: (type: Creatable) => void;
  /** Wo die Stecknadel zeigt (Vorgabe: dieses Fenster). */
  host?: PinHost;
  /** **In der Wölbung am Handy** (`ui/wave-sheet`): Fläche, Griff und Schliessen kommen von ihr – hier steht nur der Inhalt.
   *  Gemeldet wird, was sie wissen muss: gerade nicht schliessbar (Aufnahme) · beiseite (die Stecknadel zeigt). */
  onNeeds?: (needs: { hold: boolean; away: boolean }) => void;
}) {
  const [phase, setPhase] = useState<Phase>({ k: 'idle' });
  const [talkId, setTalkId] = useState<number | null>(null);
  const [about, setAbout] = useState<CaptureHint | null>(hint);
  const [draft, setDraftState] = useState<Draft>(loadDraft);
  const [picking, setPicking] = useState(false);
  const [problem, setProblem] = useState('');
  /** Die Stecknadel fand den Artikel der Software nicht – leise gesagt, nicht verschwiegen. */
  const [homeless, setHomeless] = useState('');
  const alive = useAlive();
  const client = useQueryClient();
  const talk = useTalk(talkId).data ?? null;
  const setDraft = (next: Draft | ((d: Draft) => Draft)) => setDraftState((d) => {
    const v = typeof next === 'function' ? next(d) : next;
    saveDraft(v);
    return v;
  });
  const setPlace = (place: string) => setDraft((d) => ({ ...d, place }));
  const spoken = useSpoken({ draft, setDraft, alive, done: () => setPhase({ k: 'idle' }), setProblem });
  const locked = phase.k === 'dictating' || spoken.unsaved;
  const dismiss = locked ? undefined : onClose;

  // Escape schliesst (nicht während eines Diktats und nicht beim Zeigen der Stecknadel), Fokus
  // zurück, Tab im Kreis – das eine Verhalten (`lib/use-dialog`).
  const dialog = useDialog(picking ? null : dismiss, { focus: 'none' });

  const needs = useRef(onNeeds);
  needs.current = onNeeds;
  useEffect(() => { needs.current?.({ hold: locked, away: picking }); }, [locked, picking]);
  useEffect(() => () => needs.current?.({ hold: false, away: false }), []);

  const { pin, forget } = usePin({ host, hint, setPicking, setPlace, setAbout, setHomeless });
  const keep = (t: Talk) => { client.setQueryData(qk.talk(t.id), t); setTalkId(t.id); };
  const overview = () => { setPhase({ k: 'idle' }); setTalkId(null); setAbout(hint); setProblem(''); };
  const dropPlace = () => { forget(); setPlace(''); setAbout(hint); setHomeless(''); };

  /** Ein Schritt der KI, live – er steht unter dem Gespräch, bis die Antwort da ist. */
  // Ein neuer Schritt: was bis dahin stand, ist nicht die Antwort – sie ist, was die KI zuletzt sagt.
  const step = (st: string) => {
    if (alive.current) setPhase((p) => (p.k === 'working' ? { ...p, steps: [...(p.steps ?? []), st], said: '' } : p));
  };
  /** Ein Stück ihrer Antwort, Wort für Wort. */
  const piece = (t: string) => {
    if (alive.current) setPhase((p) => (p.k === 'working' ? { ...p, said: (p.said ?? '') + t } : p));
  };

  /**
   * ►► **Senden und live zuhören** – erst jetzt entsteht die Nachricht (und mit der ersten das
   * Gespräch); darunter, was die KI gerade tut, dann ihre Antwort, Wort für Wort. Antwortet sie,
   * nachdem das «+» zu ist, meldet es sich. Scheitert es, steht der Entwurf wieder im Feld. ◄◄
   */
  async function send(text: string, files: TalkFile[]): Promise<boolean> {
    const sent = draft;
    setDraft(EMPTY_DRAFT);
    setPhase({ k: 'working', steps: [] });
    setProblem('');
    const into = talkId || null;
    let id = into;                                // ein neues Gespräch hat seine Nummer ab der ersten Zeile
    try {
      await api.say(sent.place ? `${sent.place}\n\n${text}` : text, {
        talk: into, hint: into ? null : about?.objectId, files,
        onTalk: (x) => { id = x.id; if (alive.current) keep(x); }, onStep: step, onText: piece,
      });
      if (!alive.current) notify('Der Assistent hat geantwortet – das Gespräch steht im «+».', Date.now(), { tone: 'info' });
      return true;
    } catch (e) {
      tell('Gespräch', 'Nicht beantwortet')(e);
      // Abgewiesen (4xx): nichts ist gespeichert – der Entwurf kommt zurück. Sonst riss nur die
      // Leitung: die Nachricht steht, die KI arbeitet zu Ende (das Gespräch zeigt es).
      const refused = e instanceof ApiError && e.status >= 400 && e.status < 500;
      if (refused) setDraft((d) => (d.text ? d : sent));
      if (alive.current) {
        const why = errorText(e, 'Nicht gesendet.');
        setProblem(refused ? why : `${why} Die KI arbeitet weiter – das Gespräch zeigt ihre Antwort, sobald sie da ist.`);
        if (id) void client.invalidateQueries({ queryKey: qk.talk(id) });
      }
      return !refused;
    } finally {
      if (alive.current) setPhase({ k: 'idle' });
    }
  }
  const halt = () => { if (talkId) api.stopTalk(talkId).catch(tell('Gespräch', 'Nicht angehalten')); };

  // Beim Zeigen tritt das «+» nur beiseite (unsichtbar, nicht ausgehängt) – der getippte Text,
  // die Aufnahme, das Warten bleiben, wie sie sind.
  const body = (
    <div className="erp-capture-body erp-scroll">
      {talk && <TalkView talk={talk} phase={phase} locked={locked} onBack={overview} onLeave={onClose}
        onChanged={() => void client.invalidateQueries({ queryKey: qk.talk(talk.id) })} />}
      {!talk && phase.k === 'working' && <Skeleton steps={phase.steps} said={phase.said} />}
      <Composer phase={phase} focus={!onNeeds} draft={draft} setDraft={setDraft} about={talk ? null : about}
        talk={talk?.id ?? null} spoken={spoken}
        onDropPlace={dropPlace} onSend={send} onPin={pin} onHalt={talkId ? halt : undefined}
        onRecord={() => { setProblem(''); spoken.begin(); setPhase({ k: 'dictating' }); }} />
      {!talk && <HintLine about={about} onDrop={phase.k === 'idle' && about ? () => setAbout(null) : undefined} />}
      {homeless && <p className="erp-capture-hint" style={{ marginTop: -6 }}>{homeless}</p>}
      {problem && <p role="alert" className="erp-capture-problem"><AlertCircle size={15} aria-hidden />{problem}</p>}
      {spoken.missing && <Missing why={spoken.missing.why} busy={spoken.busy} onAgain={spoken.again} onLeave={spoken.leave} />}
      {/* `inert`: auch mit der Tastatur geht hier nichts zu, solange eine Aufnahme noch nicht Text ist. */}
      <div className="erp-capture-rest" aria-disabled={phase.k !== 'idle' || locked || undefined} inert={phase.k !== 'idle' || locked}>
        <TalkList current={talkId} onTalk={(t) => { keep(t); setPhase({ k: 'idle' }); }} />
        {!talk && <CreateTiles onCreate={onCreate} />}
      </div>
    </div>
  );
  if (onNeeds) {
    return (
      <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} role="dialog" aria-modal="true" aria-label="Assistent"
        className="erp-capture-in" {...{ [PIN_UI]: 'true' }}>{body}</div>
    );
  }
  return createPortal(
    <div className="erp-capture-scrim" onClick={dismiss}
      style={picking ? { visibility: 'hidden', pointerEvents: 'none' } : undefined}>
      <div ref={dialog.ref} onKeyDown={dialog.onKeyDown}
        role="dialog" aria-modal="true" aria-label="Assistent" className="erp-capture-sheet"
        {...{ [PIN_UI]: 'true' }} onClick={(e) => e.stopPropagation()}>
        <PullBar sheet={() => dialog.ref.current} onClose={dismiss} />
        {body}
      </div>
    </div>,
    document.body,
  );
}

/** Eine Tondatei? (Windows nennt die Sorte oft nicht – dann zählt die Endung.) */
const isAudio = (f: File) => f.type.startsWith('audio/')
  || (AUDIO_ENDINGS as readonly string[]).includes(f.name.split('.').pop()?.toLowerCase() ?? '');

type Spoken = ReturnType<typeof useSpoken>;

/**
 * ►► **Gesprochenes wird Text im Feld** – EINE Stelle für Diktat und Tondatei. ◄◄ Beim Diktieren steht jeder feste
 * Satz gleich im Entwurf (`lib/draft`), das Vorläufige nur in der Anzeige (`preview`). Fehlte live etwas, schreibt der
 * Server die ganze Aufnahme am Stück ab, und ihr Text ersetzt den halben. Scheitert auch das, bleibt die Aufnahme hier
 * (`missing`), bis jemand sagt: noch einmal, oder so lassen.
 */
function useSpoken({ draft, setDraft, alive, done, setProblem }: {
  draft: Draft; setDraft: (f: (d: Draft) => Draft) => void; alive: { current: boolean };
  done: () => void; setProblem: (s: string) => void;
}) {
  const [preview, setPreview] = useState<string | null>(null);
  /** So viele Tondateien und Aufnahmen werden gerade am Stück abgeschrieben. */
  const [running, setRunning] = useState(0);
  const [missing, setMissing] = useState<(NonNullable<Dictated['missing']> & { left: string }) | null>(null);
  /** Was im Feld stand, als das Diktat begann. */
  const base = useRef('');
  const write = (text: string) => setDraft((d) => (d.text === text ? d : { ...d, text }));

  /** Der Text ins Feld – ist das «+» unterdessen zu, in den Entwurf, und es meldet sich. */
  function put(change: (text: string) => string, what: string) {
    if (alive.current) { setDraft((d) => ({ ...d, text: change(d.text) })); return; }
    const d = loadDraft();
    saveDraft({ ...d, text: change(d.text) });
    notify(`${what} ist abgeschrieben – der Text steht im «+».`, Date.now(), { tone: 'info' });
  }

  async function rescue(m: { audio: Blob; seconds: number; left: string }) {
    setRunning((n) => n + 1);
    try {
      const said = await api.transcribe(m.audio, 'Diktat', m.seconds);
      if (said) put((text) => instead(text, base.current, m.left, said), 'Das Diktat');
      else if (m.left !== base.current) throw new Error('am Stück war nichts zu hören.');
      else if (alive.current) setProblem('Es war nichts zu hören.');
      setMissing(null);
    } catch (e) {
      if (!alive.current) tell('Diktat', 'Nicht alles ist Text geworden')(e);
      setMissing({ ...m, why: errorText(e, 'Die Aufnahme liess sich nicht abschreiben.') });
    } finally { setRunning((n) => n - 1); }
  }

  /** Eine Tondatei – der Text kommt ans Ende des Feldes, auch wenn das «+» unterdessen zu ist. */
  async function file(f: File) {
    if (f.size > AUDIO_MAX_MB * 1024 * 1024) {
      setProblem(`«${f.name}» ist zu gross (höchstens ${AUDIO_MAX_MB} MB).`);
      return;
    }
    setRunning((n) => n + 1);
    try {
      const said = await api.transcribe(f, f.name);
      if (!said) notify(`In «${f.name}» war nichts zu hören.`, Date.now(), { tone: 'info' });
      else put((text) => under(text, said), `«${f.name}»`);
    } catch (e) { tell(`Tondatei «${f.name}»`, 'Nicht abgeschrieben')(e); }
    finally { setRunning((n) => n - 1); }
  }

  return {
    preview, missing, file, busy: running > 0, unsaved: !!missing,
    begin: () => { base.current = draft.text; setPreview(draft.text); setMissing(null); },
    onText: (text: string, now: string) => {
      write(under(base.current, text));
      setPreview(under(base.current, join(text, now)));
    },
    onDone: (d: Dictated) => {
      const left = under(base.current, d.text);
      write(left);
      setPreview(null);
      done();
      if (d.missing) { setMissing({ ...d.missing, left }); void rescue({ ...d.missing, left }); }
      else if (!d.text) setProblem('Es war nichts zu hören.');
    },
    onDiscard: () => { write(base.current); setPreview(null); done(); },
    onFailed: (why: string) => { setPreview(null); done(); setProblem(why); },
    again: () => { if (missing) void rescue(missing); },
    leave: () => setMissing(null),
  };
}

/** Lebt das Fenster noch? (Eine Antwort, die nach dem Schliessen kommt, meldet sich.) */
function useAlive() {
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  return alive;
}

/**
 * ►► **Die Stecknadel** – das «+» tritt beiseite, man zeigt auf die Stelle, das «+» kommt
 * zurück mit «Stelle: ERP · …» bzw. «Stelle: Website · …» im Feld. Der Hinweis wird die
 * Betreiber-Gesellschaft – dort hängt die Rückmeldung als Notiz. ◄◄
 */
function usePin({ host, hint, setPicking, setPlace, setAbout, setHomeless }: {
  host?: PinHost; hint: CaptureHint | null; setPicking: (b: boolean) => void;
  setPlace: (s: string) => void; setAbout: (h: CaptureHint | null) => void; setHomeless: (s: string) => void;
}) {
  // Das laufende Zeigen (zum Aufräumen) und eine Nummer je Zeigen: eine späte Antwort der Suche
  // nach dem Betreiber gilt nur, solange niemand die Stelle wieder entfernt oder neu gezeigt hat.
  const stopRef = useRef<() => void>(() => undefined);
  const turn = useRef(0);
  // Wird das «+» mitten im Zeigen entfernt: Listener, Fadenkreuz und Leiste gehen mit.
  useEffect(() => () => stopRef.current(), []);
  const pin = () => {
    const where = host ?? { doc: document, win: window, hide: () => undefined, show: () => undefined };
    const mine = ++turn.current;
    setPicking(true);
    where.hide();
    let offEsc: () => void = () => undefined;
    const back = () => { offEsc(); stopRef.current = () => undefined; where.show(); setPicking(false); };
    // Erst nach diesem Klick zeigen – sonst wählte der Klick auf 📌 schon die Stelle.
    window.setTimeout(() => {
      const stop = pickPlace(where.doc, (el) => {
        setPlace(describePlace(el, hint?.objectId, where.win));
        back();
        void operatorHome().then((home) => {
          if (turn.current !== mine) return;
          setAbout(home);
          setHomeless(home ? '' : 'Es gibt keinen Betreiber – die KI legt es ab, wo es passt.');
        }, tell('Betreiber', 'Nicht gefunden'));
      }, back);
      stopRef.current = () => { stop(); back(); };
      // Eingebettet bleibt der Fokus in diesem (unsichtbaren) Fenster – Esc auch hier hören.
      if (where.doc !== document) {
        const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') stopRef.current(); };
        document.addEventListener('keydown', esc, true);
        offEsc = () => document.removeEventListener('keydown', esc, true);
      }
    }, 0);
  };
  return { pin, forget: () => { turn.current += 1; } };
}

/** **Die Heimat einer Rückmeldung zur Software** – die Betreiber-Gesellschaft (`is_operator`,
 *  am Server `sites.find_operator`); ob ERP oder Website, sagt die Zeile «Stelle: …». */
async function operatorHome(): Promise<CaptureHint | null> {
  const op = (await api.getCompanies()).find((c) => c.is_operator);
  return op?.object_id ? { objectId: op.object_id, label: op.legal_name || op.company_name } : null;
}

/** «zu 100000123 · Hans Muster ✕» – wohin die KI zuerst schaut. */
function HintLine({ about, onDrop }: { about: CaptureHint | null; onDrop?: () => void }) {
  if (!about) return null;
  return (
    <div className="erp-capture-hint">
      <span style={{ flex: 'none' }}>zu</span>
      <ObjId value={about.objectId} />
      <span className="truncate" style={{ minWidth: 0 }}>{about.label}</span>
      {onDrop && (
        <button type="button" onClick={onDrop} aria-label="Ohne diesen Datensatz" data-tip="Ohne diesen Datensatz"
          className="erp-capture-x"><X size={13} /></button>
      )}
    </div>
  );
}

/**
 * ►► **Die Eingabe** – das Feld bleibt immer stehen. Darin: die Stecknadel und Anhänge als Chips, «schreibt ab …»,
 * solange eine Aufnahme oder Tondatei abgeschrieben wird. Darunter die Leiste: 📷 📄 📌 … 🎤 ➤ – beim Diktieren ✕, Zeit,
 * Pegel, ■; während die KI antwortet ist ➤ der Stopp. Dateien kommen auch mit Ctrl+V oder per Hineinziehen. ◄◄
 */
function Composer({ phase, focus, draft, setDraft, about, talk, spoken, onDropPlace, onSend, onPin, onHalt, onRecord }: {
  phase: Phase; draft: Draft;
  /** Gleich tippen können – am Handy nicht: die Tastatur nähme die halbe Fläche, dabei will man oft diktieren oder scannen. */
  focus: boolean; setDraft: (f: (d: Draft) => Draft) => void; about: CaptureHint | null;
  talk: number | null; spoken: Spoken; onDropPlace: () => void;
  onSend: (text: string, files: TalkFile[]) => Promise<boolean>; onPin: () => void; onHalt?: () => void;
  onRecord: () => void;
}) {
  const [files, setFiles] = useState<TalkFile[]>([]);
  const [uploading, setUploading] = useState(0);
  const [over, setOver] = useState(false);
  const [mic] = useState(canRecord);
  const [scanning, setScanning] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const idle = phase.k === 'idle';
  const dictating = phase.k === 'dictating';
  const stopDictation = useRef<() => void>(() => undefined);
  // Gesendet wird erst, wenn alles Gesprochene dasteht.
  const ready = idle && !uploading && !spoken.busy && !spoken.missing && (!!draft.text.trim() || files.length > 0);
  // Beim Diktieren sieht man das Neueste.
  const box = useRef<HTMLDivElement>(null);
  // Der Knopf, der den Fokus hatte, ist weg (🎤 ↔ ■): er gehört ins Feld – so hält Enter an, und danach schreibt man weiter.
  const dictated = useRef(dictating);
  useEffect(() => {
    if (dictated.current !== dictating) box.current?.querySelector('textarea')?.focus();
    dictated.current = dictating;
  }, [dictating]);
  useEffect(() => {
    const field = spoken.preview === null ? null : box.current?.querySelector('textarea');
    if (field) field.scrollTop = field.scrollHeight;
  }, [spoken.preview]);
  /** Eine Datei in den Korb – mehrere gescannte Seiten werden dort EIN PDF. */
  async function upload(parts: Blob[], name: string) {
    setUploading((n) => n + 1);
    try {
      const ref = await api.addTalkFile(parts, name);
      setFiles((x) => [...x, ref]);
    } catch (e) { tell(`Datei «${name}»`, 'Nicht angehängt')(e); }
    finally { setUploading((n) => n - 1); }
  }
  async function attach(list: FileList | File[] | null) {
    if (dictating) { notify('Zuerst das Diktat beenden, dann die Datei.', Date.now(), { tone: 'info' }); return; }
    for (const f of Array.from(list ?? [])) await (isAudio(f) ? spoken.file(f) : upload([f], f.name || 'Datei'));
  }
  async function submit() {
    if (!ready) return;
    const with_ = files;
    setFiles([]);
    // Scheitert es, kommen die Dateien zurück (den Text bringt der Entwurf zurück).
    if (!(await onSend(draft.text.trim(), with_))) setFiles((f) => (f.length ? f : with_));
  }
  return (
    <div ref={box} className={over ? 'erp-composer erp-composer-drop' : 'erp-composer'}
      onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); setOver(true); } }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        if (!e.dataTransfer.files.length) return;
        e.preventDefault();
        setOver(false);
        void attach(e.dataTransfer.files);
      }}>
      {(draft.place || files.length > 0 || uploading > 0 || spoken.busy) && (
        <div className="erp-composer-files">
          {draft.place && (
            <span className="erp-talk-file erp-composer-pin" data-tip={draft.place}>
              <MapPin size={13} aria-hidden style={{ flex: 'none' }} />
              <span className="truncate" style={{ minWidth: 0 }}>{draft.place.replace(/^Stelle:\s*/, '')}</span>
              {idle && <button type="button" onClick={onDropPlace} aria-label="Stelle entfernen" className="erp-capture-x"><X size={12} /></button>}
            </span>
          )}
          {files.map((f) => (
            <span key={f.token} className="erp-talk-file">
              <FileText size={13} aria-hidden />{f.name}
              <button type="button" onClick={() => setFiles((x) => x.filter((y) => y.token !== f.token))}
                aria-label={`«${f.name}» entfernen`} className="erp-capture-x"><X size={12} /></button>
            </span>
          ))}
          {uploading > 0 && <span className="erp-talk-file"><Loader2 size={13} className="animate-spin" />lädt …</span>}
          {spoken.busy && <span className="erp-talk-file" aria-hidden><Loader2 size={13} className="animate-spin" />schreibt ab …</span>}
        </div>
      )}
      <span role="status" className="sr-only">{spoken.busy ? 'Schreibt ab …' : ''}</span>
      <TextArea name="capture" value={spoken.preview ?? draft.text} onChange={(text) => setDraft((d) => ({ ...d, text }))} readOnly={dictating}
        autoFocus={focus} rows={2} placeholder={dictating ? 'Sprechen …' : talk ? 'Antworten …' : 'Was gibt’s? Schreiben oder diktieren …'}
        aria-label="Was ich dem Assistenten sage" className="erp-composer-input"
        onPaste={(e) => {
          if (!e.clipboardData.files.length) return;
          e.preventDefault();
          void attach(e.clipboardData.files);
        }}
        onKeyDownCapture={(e) => {
          if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing) return;
          e.preventDefault();
          if (dictating) stopDictation.current(); else void submit();
        }} />
      <div className="erp-composer-bar">
        {dictating ? (
          <DictationBar onText={spoken.onText} onDone={spoken.onDone} onDiscard={spoken.onDiscard}
            onFailed={spoken.onFailed} stopRef={stopDictation} />
        ) : (
          <>
            <button type="button" disabled={!idle} onClick={() => setScanning(true)} className="erp-icbtn" aria-label="Scannen" data-tip="Scannen – ins Gespräch (mehrere Seiten werden ein PDF)"><Camera size={18} /></button>
            <button type="button" disabled={!idle} onClick={() => file.current?.click()} className="erp-icbtn" aria-label="Datei" data-tip="Datei – ins Gespräch (auch einfügen oder hineinziehen); eine Tondatei wird Text"><FileText size={18} /></button>
            <button type="button" disabled={!idle} onClick={onPin} className={draft.place ? 'erp-icbtn erp-icbtn-on' : 'erp-icbtn'}
              aria-label="Stelle zeigen" data-tip="Auf eine Stelle zeigen – Rückmeldung zur Software"><MapPin size={18} /></button>
            {/* Dateiwahl: begründete Ausnahme von RAW_FIELD (eslint.config.mjs) */}
            {/* 📷 = derselbe Scanner wie «Dokument scannen»: Blatt finden, Ecken, Seiten. */}
            {scanning && (
              <DocScanner onCancel={() => setScanning(false)} onDone={(pages) => {
                setScanning(false);
                void upload(pages, pages.length > 1 ? 'scan.pdf' : 'scan.jpg');
              }} />
            )}
            <input ref={file} type="file" multiple hidden
              onChange={(e) => { void attach(e.target.files); e.target.value = ''; }} />
            <span style={{ flex: 1 }} />
            {mic && <button type="button" disabled={!idle || spoken.busy || !!spoken.missing} onClick={onRecord} className="erp-icbtn" aria-label="Diktieren" data-tip="Diktieren – der Text erscheint, während du sprichst"><Mic size={18} /></button>}
            {phase.k === 'working' ? (
              <button type="button" disabled={!onHalt} onClick={onHalt} aria-label="Stopp" data-tip="Stopp – die KI hält an"
                className="erp-send erp-send-stop"><Square size={13} fill="currentColor" /></button>
            ) : (
              <button type="button" disabled={!ready} onClick={() => void submit()} aria-label="Senden" data-tip="Senden (Enter)"
                className={ready ? 'erp-send erp-send-go' : 'erp-send'}><ArrowUp size={18} /></button>
            )}
          </>
        )}
      </div>
    </div>
  );
}

/**
 * ►► **Das Gespräch** – was ich sagte (rechts), was die KI antwortet (links), die Vorschläge als
 * Karten, der Reihe nach. Oben «←» zur Übersicht; während die KI antwortet, ihr Text live. ◄◄
 */
function TalkView({ talk, phase, locked, onBack, onLeave, onChanged }: {
  talk: Talk; phase: Phase; locked: boolean; onBack: () => void; onLeave: () => void; onChanged: () => void;
}) {
  const working = phase.k === 'working';
  const steps = working ? phase.steps : undefined;
  const said = working ? phase.said : undefined;
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { jumpTo(end.current, 'nearest'); },
    [talk.messages.length, talk.handgriffe.length, steps?.length, said?.length]);
  // **Was noch zu entscheiden ist, steht zuunterst**: offene
  // Vorschläge gesammelt unter der letzten Antwort, in der Reihe, in der sie entstanden – wie eine
  // Liste «noch zu tun». Übernommene und weggelegte bleiben, wo sie geschahen: hinter der Antwort der
  // KI, die sie vorbereitete (sie entsteht vor ihrem Text, darum hinter der nächsten Antwort).
  const answers = talk.messages.filter((m) => m.by === 'ai').map((m) => m.id);
  const after = (id: number) => (answers.find((a) => a > id) ?? id) + 0.5;
  const live = (h: Talk['handgriffe'][number]) => h.state === 'open';
  const card = (h: Talk['handgriffe'][number]) =>
    <HandgriffCard key={`h${h.id}`} h={h} onChanged={onChanged} onLeave={onLeave} />;
  const items = [
    ...talk.messages.map((m) => ({ order: m.id, el: <Bubble key={`m${m.id}`} m={m} /> })),
    ...talk.handgriffe.filter((h) => !live(h)).map((h) => ({ order: after(h.id), el: card(h) })),
  ].sort((a, b) => a.order - b.order);
  const pending = talk.handgriffe.filter(live).sort((a, b) => a.id - b.id);
  return (
    <div className="erp-talk" inert={locked}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <button type="button" onClick={onBack} disabled={working} className="erp-icbtn"
          aria-label="Zur Übersicht" data-tip="Zur Übersicht – das Gespräch bleibt dort">
          <ArrowLeft size={16} />
        </button>
        <MessageSquare size={14} aria-hidden style={{ color: 'var(--fg-3)' }} />
        <span className="ix-micro is-quiet" style={{ flex: 1 }}>
          Gespräch
          {talk.hint_object_id ? <>{SEP}<ObjId value={talk.hint_object_id} /></> : null}
        </span>
      </div>
      {items.map((x) => x.el)}
      {working && <Skeleton steps={steps} said={said} />}
      {pending.map(card)}
      {!working && talk.problem && <p className="erp-capture-hint" role="status">{talk.problem}</p>}
      <div ref={end} />
    </div>
  );
}

function Bubble({ m }: { m: Talk['messages'][number] }) {
  return (
    <div className={m.by === 'person' ? 'erp-bubble erp-bubble-me' : 'erp-bubble'}>
      {m.by === 'ai' ? <Markdown text={m.text} /> : <span style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{m.text}</span>}
      {(m.files ?? []).map((f) => <span key={f.token} className="erp-talk-file"><FileText size={13} aria-hidden />{f.name}</span>)}
    </div>
  );
}

/**
 * ►► **Während die KI arbeitet** – was sie gerade tut, Schritt für Schritt («liest …», «bereitet vor:
 * …»), dann ihr Text, Wort für Wort; bis er kommt, die graue Form der Antwort. ◄◄
 */
function Skeleton({ steps, said }: { steps?: string[]; said?: string }) {
  return (
    <div className="erp-capture-skel" aria-busy="true" aria-label="Der Assistent antwortet">
      {(steps ?? []).length > 0 && (
        <ol className="erp-talk-steps" aria-live="polite">
          {(steps ?? []).map((st, i) => (
            <li key={i} className={i === (steps ?? []).length - 1 && !said ? 'erp-talk-step-now' : undefined}>
              {i === (steps ?? []).length - 1 && !said ? <Loader2 size={12} className="animate-spin" aria-hidden /> : <Check size={12} aria-hidden />}
              <span>{st}</span>
            </li>
          ))}
        </ol>
      )}
      {said ? <div className="erp-bubble" aria-live="polite"><Markdown text={said} /></div> : (
        <>
          <span className="erp-skel" style={{ height: 12, width: '72%' }} />
          <span className="erp-skel" style={{ height: 12, width: '54%' }} />
        </>
      )}
    </div>
  );
}

/** Ein Diktat, das nicht vollständig Text wurde: die Aufnahme ist noch da – noch einmal, oder so lassen. */
function Missing({ why, busy, onAgain, onLeave }: { why: string; busy: boolean; onAgain: () => void; onLeave: () => void }) {
  useEffect(() => {
    const ask = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ''; };
    window.addEventListener('beforeunload', ask);
    return () => window.removeEventListener('beforeunload', ask);
  }, []);
  if (busy) return null;            // «schreibt ab …» steht schon im Feld
  return (
    <div className="erp-capture-part" role="alert">
      <p className="erp-capture-problem" style={{ margin: 0 }}>
        <AlertCircle size={15} aria-hidden />Nicht alles ist Text geworden: {why}
      </p>
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" onClick={onLeave} className="erp-actbtn erp-actbtn-neutral" style={{ height: 44, flex: 1 }}>So lassen</button>
        <button type="button" onClick={onAgain} className="erp-actbtn erp-actbtn-primary" style={{ height: 44, flex: 1 }}>Noch einmal</button>
      </div>
    </div>
  );
}

/** Meine Gespräche: die offenen, darunter die der letzten Tage – antippen öffnet es hier, im selben Fenster. */
function TalkList({ current, onTalk }: { current: number | null; onTalk: (t: Talk) => void }) {
  const talks = (useTalks().data ?? []).filter((t) => t.id !== current);
  const groups = [
    { title: 'Offene Gespräche', rows: talks.filter((t) => t.open) },
    { title: 'Zuletzt', rows: talks.filter((t) => !t.open) },
  ].filter((g) => g.rows.length > 0);
  return groups.map((g) => (
    <div key={g.title} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <span className="ix-micro is-quiet">{g.title}</span>
      {g.rows.map((t) => <TalkRow key={t.id} t={t} onOpen={() => onTalk(t)} />)}
    </div>
  ));
}

function TalkRow({ t, onOpen }: { t: Talk; onOpen: () => void }) {
  const open = t.handgriffe.filter((h) => h.state === 'open').length;
  return (
    <button type="button" onClick={onOpen} className="erp-capture-row">
      <MessageSquare size={15} style={{ flex: 'none', color: 'var(--fg-3)' }} />
      <span className="truncate" style={{ flex: 1, minWidth: 0 }}>{t.messages[0]?.text || 'Gespräch'}</span>
      <span className="tabular-nums erp-capture-when">
        {open ? `${open} Vorschl${open === 1 ? 'ag' : 'äge'}${SEP}` : t.waiting ? `wartet${SEP}` : ''}
        {when(t.messages[t.messages.length - 1]?.at ?? t.at)}
      </span>
      <ChevronRight size={15} aria-hidden style={{ flex: 'none', color: 'var(--fg-4)' }} />
    </button>
  );
}

/** «Neu anlegen» – wie bisher, eckig in den Farben des Feeds. */
function CreateTiles({ onCreate }: { onCreate: (type: Creatable) => void }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <span className="ix-micro is-quiet">Neu anlegen</span>
      <div className="erp-capture-create">
        {CREATE.map(({ type, record, label }) => {
          const meta = TYPE_META[record];
          const Icon = meta.icon;
          return (
            <button key={type} type="button" onClick={() => onCreate(type)} className="erp-capture-tile"
              style={{ background: meta.bg, color: meta.fg }}>
              <Icon size={20} />
              <span>{label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
