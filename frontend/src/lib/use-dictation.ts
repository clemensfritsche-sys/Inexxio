'use client';

import { useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';
import { notify, tell } from '@/lib/notice';
import { LiveText, MAX_MS, VOICE_LEVEL, gap, pickMime, silence, type Said } from '@/lib/dictation';

/**
 * ►►► **Diktieren im Browser** – ein Mikrofon, zwei Wege. ◄◄◄
 *
 * 1. **Live**: der Ton geht in Stücken zu 100 ms zum Server (`public/dictation-….js` → `lib/dictation.LiveText`), der
 *    Text kommt zurück, während man spricht.
 * 2. **Die Sicherheitskopie** (`MediaRecorder`, klein): sie bleibt hier im Browser und geht nur hinaus, wenn live
 *    etwas fehlte – dann schreibt der Server sie am Stück ab.
 *
 * Mikrofon und Leitung gehen miteinander auf; aufgenommen wird, sobald das Mikrofon offen ist. Ein ausgefallenes
 * Mikrofon, 30 s Stille und 9 Minuten halten an wie ■. **Freigegeben wird immer.**
 */

/** Kann dieser Browser aufnehmen? Sonst steht kein Knopf da. */
export function canRecord(): boolean {
  return typeof window !== 'undefined' && typeof window.MediaRecorder === 'function'
    && typeof navigator.mediaDevices?.getUserMedia === 'function';
}

/** Der Ton-Faden – die Nummer zählt hoch, wenn sich die Datei ändert. */
const WORKLET = '/dictation-1.js';
const BITRATE = 24_000;
/** Wie viele Balken der Pegel zeigt und wie oft er sich bewegt (ruhig: 10 je Sekunde). */
const LEVEL_BARS = 44;
const LEVEL_MS = 100;
/** So lange darf das Mikrofon stumm sein (`mute`), bevor es als getrennt gilt. */
const MUTE_MS = 5_000;
/** So lange wartet «los» auf den Ton-Faden – danach nimmt nur die Sicherheitskopie auf. */
const READY_MS = 2_000;

/** Was beim Anhalten herauskommt: der Text – und die Aufnahme, falls er nicht vollständig ist. */
export interface Dictated { text: string; missing: { audio: Blob; seconds: number; why: string } | null }

interface Handlers {
  /** Der Text bis jetzt: fest, und was gerade noch im Werden ist. */
  onText: (text: string, now: string) => void;
  onDone: (d: Dictated) => void;
  onFailed: (why: string) => void;
}

/** Der Grund in einem Satz – das Mikrofon sagt es nur als Fehlername. */
function micProblem(e: unknown): string {
  const name = e instanceof DOMException ? e.name : '';
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'Kein Zugriff auf das Mikrofon – im Browser erlauben.';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'Kein Mikrofon gefunden.';
  if (name === 'NotReadableError') return 'Das Mikrofon ist gerade belegt.';
  return e instanceof Error && e.message ? e.message : 'Die Aufnahme liess sich nicht starten.';
}

/** Ein Pegel 0…1 aus dem Signal – in dB, damit leises Sprechen sichtbar bleibt. */
function levelOf(buf: Float32Array): number {
  let sum = 0;
  for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
  const db = 20 * Math.log10(Math.sqrt(sum / buf.length) || 1e-8);
  return Math.min(1, Math.max(0, (db + 60) / 50));
}

/** Die Sicherheitskopie: alle 5 s ein Stück, am Ende eine Datei. */
function copyOf(stream: MediaStream, onLost: () => void) {
  const mimeType = pickMime((m) => MediaRecorder.isTypeSupported(m));
  const r = new MediaRecorder(stream, { audioBitsPerSecond: BITRATE, ...(mimeType ? { mimeType } : {}) });
  const parts: Blob[] = [];
  const stopped = new Promise<void>((resolve) => { r.onstop = () => resolve(); });
  r.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
  r.onerror = onLost;
  r.start(5_000);
  return {
    async stop(): Promise<Blob> {
      if (r.state !== 'inactive') r.stop();
      // Endete die Spur von selbst, kommt das letzte Stück trotzdem noch.
      await Promise.race([stopped, new Promise((resolve) => { setTimeout(resolve, 2_000); })]);
      return new Blob(parts, { type: r.mimeType || mimeType || 'audio/webm' });
    },
  };
}

/** Der Ton in Stücken für die Leitung – `stop()` holt das letzte, angefangene Stück. */
async function pieces(audio: AudioContext, source: AudioNode, onPiece: (pcm: ArrayBuffer) => void) {
  await audio.audioWorklet.addModule(WORKLET);
  const node = new AudioWorkletNode(audio, 'dictation', { numberOfOutputs: 0 });
  let flushed: () => void = () => undefined;
  node.port.onmessage = (e: MessageEvent<ArrayBuffer | null>) => { if (e.data) onPiece(e.data); else flushed(); };
  source.connect(node);
  return () => new Promise<void>((resolve) => {
    flushed = resolve;
    setTimeout(resolve, 300);
    node.port.postMessage('flush');
  });
}

/** Der Bildschirm bleibt an, solange aufgenommen wird; gibt das Lösen zurück. */
function keepAwake(): () => void {
  let lock: WakeLockSentinel | null = null;
  let over = false;
  const ask = () => {
    if (!('wakeLock' in navigator) || document.visibilityState !== 'visible' || lock || over) return;
    navigator.wakeLock.request('screen').then((l) => {
      if (over) { void l.release().catch(tell('Bildschirm', 'Nicht freigegeben')); return; }
      lock = l;
      l.addEventListener('release', () => { if (lock === l) lock = null; });
    }, (e: unknown) => {
      // Verweigert (Stromsparen, Rechte) ist wie «gibt es nicht» – aufgenommen wird trotzdem.
      if (e instanceof DOMException && e.name === 'NotAllowedError') return;
      tell('Bildschirm bleibt an', 'Nicht möglich')(e);
    });
  };
  document.addEventListener('visibilitychange', ask);
  ask();
  return () => {
    over = true;
    document.removeEventListener('visibilitychange', ask);
    void lock?.release().catch(tell('Bildschirm', 'Nicht freigegeben'));
  };
}

/** Meldet einmal, wenn das Mikrofon weg ist (Spur beendet, länger stumm). */
function watch(stream: MediaStream, onLost: () => void): () => void {
  let muted: ReturnType<typeof setTimeout> | undefined;
  const [track] = stream.getAudioTracks();
  if (!track) return () => undefined;
  track.onended = onLost;
  track.onmute = () => { clearTimeout(muted); muted = setTimeout(onLost, MUTE_MS); };
  track.onunmute = () => clearTimeout(muted);
  return () => { clearTimeout(muted); track.onended = null; track.onmute = null; track.onunmute = null; };
}

export function useDictation(handlers: Handlers) {
  const [phase, setPhase] = useState<'starting' | 'live' | 'finishing'>('starting');
  const [elapsed, setElapsed] = useState(0);
  const [levels, setLevels] = useState<number[]>(() => Array<number>(LEVEL_BARS).fill(0));
  /** Live kommt gerade kein Text – aufgenommen wird weiter. */
  const [broken, setBroken] = useState('');
  const to = useRef(handlers);
  to.current = handlers;
  const act = useRef({ stop: () => undefined as void, discard: () => undefined as void });

  useEffect(() => {
    let over = false;           // entfernt oder verworfen: niemand wartet mehr
    let finishing = false;
    let began = 0;
    let spoke = false;
    /** Ab hier zeigt die Leiste «los» – ab hier muss jeder Ton hinaus. */
    let shown = 0;
    const quiet = silence(Date.now());
    let stream: MediaStream | null = null;
    let copy: ReturnType<typeof copyOf> | null = null;
    let lastPiece: () => Promise<void> = () => Promise.resolve();
    const frees: (() => void)[] = [];
    const live = new LiveText(() => api.dictationLine(), () => {
      if (over) return;
      setBroken(live.why);
      quiet.hear(1, Date.now());                // es kommt Text: auch leise gesprochen ist gesprochen
      to.current.onText(live.text, live.now);
    });

    const free = () => {
      frees.splice(0).forEach((f) => f());
      stream?.getTracks().forEach((t) => t.stop());
      stream = null;
    };
    const drop = () => { over = true; live.drop(); free(); };

    async function finish() {
      if (finishing || over || !copy) return;
      finishing = true;
      setPhase('finishing');
      const seconds = (Date.now() - began) / 1000;
      const due = (Date.now() - (shown || began)) / 1000;
      await lastPiece();
      const both: Promise<[Blob, Said]> = Promise.all([copy.stop(), live.end()]);
      free();
      const [audio, said] = await both;
      if (over) return;
      over = true;
      // Jemand sprach, und es kam nichts – oder nicht aller Ton ging hinaus: auch dann fehlt etwas.
      const whole = said.complete && !gap(due, live.sent) && (!!said.text || !spoke);
      to.current.onDone({ text: said.text, missing: whole ? null
        : { audio, seconds, why: said.why || 'Live kam nicht alles an.' } });
    }
    act.current = { stop: () => void finish(), discard: drop };

    const lost = () => {
      if (finishing || over) return;
      notify('Das Mikrofon ist weg – was bis dahin gesagt wurde, steht im Feld.', Date.now(), { tone: 'info' });
      void finish();
    };

    async function hearLive(src: MediaStream) {
      const audio = new AudioContext();
      frees.push(() => { audio.onstatechange = null; void audio.close().catch(tell('Ton', 'Nicht geschlossen')); });
      // Ein Anruf oder Siri hält den Ton an: gleich wieder los (was dazwischen fehlt, sieht `gap`).
      const wake = () => { if (audio.state !== 'running' && audio.state !== 'closed') void audio.resume().catch(tell('Ton', 'Nicht gestartet')); };
      audio.onstatechange = wake;
      wake();
      const source = audio.createMediaStreamSource(src);
      const analyser = audio.createAnalyser();
      analyser.fftSize = 1024;
      source.connect(analyser);
      const buf = new Float32Array(analyser.fftSize);
      const t = setInterval(() => {
        analyser.getFloatTimeDomainData(buf);
        const level = levelOf(buf);
        spoke ||= level >= VOICE_LEVEL;
        setLevels((l) => [...l.slice(1), level]);
        if (quiet.hear(level, Date.now())) void finish();
      }, LEVEL_MS);
      frees.push(() => clearInterval(t));
      lastPiece = await pieces(audio, source, (pcm) => live.push(pcm));
    }

    async function begin() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
        });
        if (over) { free(); return; }
        copy = copyOf(stream, lost);
        began = Date.now();
        frees.push(watch(stream, lost), keepAwake());
        // Ohne Ton-Faden kein Live-Text und kein Pegel – die Sicherheitskopie läuft trotzdem.
        const hearing = hearLive(stream).catch((e: unknown) => { spoke = true; if (!over) tell('Mitschreiben', 'Geht hier nicht')(e); });
        await Promise.race([hearing, new Promise((resolve) => { setTimeout(resolve, READY_MS); })]);
        if (over || finishing) return;
        shown = Date.now();
        quiet.hear(1, shown);
        setPhase('live');
        const clock = setInterval(() => {
          setElapsed(Date.now() - began);
          if (Date.now() - began < MAX_MS || finishing) return;
          notify('Nach 9 Minuten ist Schluss – der Text steht im Feld. Für mehr einfach weiter aufnehmen.', Date.now(), { tone: 'info' });
          void finish();
        }, 250);
        frees.push(() => clearInterval(clock));
      } catch (e) {
        if (over) return;
        drop();
        to.current.onFailed(micProblem(e));
      }
    }

    const onLeave = (e: BeforeUnloadEvent) => { if (!over && copy) { e.preventDefault(); e.returnValue = ''; } };
    window.addEventListener('beforeunload', onLeave);
    void begin();
    return () => { drop(); window.removeEventListener('beforeunload', onLeave); };
  }, []);

  return { phase, elapsed, levels, broken, stop: () => act.current.stop(), discard: () => act.current.discard() };
}
