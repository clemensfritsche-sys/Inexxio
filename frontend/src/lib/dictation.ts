/**
 * ►►► **Diktieren – die reine Logik** (Server: `services/dictation`). ◄◄◄
 *
 * Ohne React und ohne Browser: die Leitung kommt von aussen (`open`), so prüft `scripts/dictation.test.mjs` sie mit
 * Attrappen. Mikrofon, Sicherheitskopie und Pegel schliesst `lib/use-dictation.ts` an.
 *
 * - **Kein Wort wartet auf die Leitung**: was gesprochen wird, bevor sie steht, liegt bereit und geht dann nach.
 * - **Reisst sie, hört niemand auf zu sprechen**: der Ton läuft in der Sicherheitskopie weiter, und am Ende sagt
 *   `end()` «nicht vollständig» – dann schreibt der Server die ganze Aufnahme am Stück ab.
 *
 * Ohne Imports, damit der Test die echte Quelle transpiliert.
 */

/** So lange Stille, dann hält das Diktat von selbst an (im Feld denkt man länger nach). */
const SILENCE_MS = 30_000;
/** Ab diesem Pegel (0…1, `use-dictation.levelOf`: −60…−10 dB) spricht jemand – darunter ist Raum. */
export const VOICE_LEVEL = 0.35;
/** So lange dauert ein Diktat höchstens (der Server hört nach 9:40 auf). */
export const MAX_MS = 9 * 60_000;
/** So lange wartet das Ende auf die letzten Wörter (der Server braucht höchstens 8 s). */
const END_MS = 12_000;

/** Meldet, wenn es lange still war – ein Laut setzt es zurück. */
export function silence(start: number, ms = SILENCE_MS, voice = VOICE_LEVEL) {
  let heard = start;
  return {
    hear(level: number, now: number): boolean {
      if (level >= voice) heard = now;
      return now - heard >= ms;
    },
  };
}

/** Was der Browser aufnehmen kann – Opus in WebM, sonst MP4 (Safari), sonst seine Vorgabe (''). */
export function pickMime(supported: (mime: string) => boolean): string {
  for (const mime of ['audio/webm;codecs=opus', 'audio/mp4']) if (supported(mime)) return mime;
  return '';
}

/** Eine Dauer: «04:07». */
export function runtime(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const two = (n: number) => String(n).padStart(2, '0');
  return `${two(Math.floor(total / 60))}:${two(total % 60)}`;
}

/** Zwei Stücke Text zu einem – mit einem Leerzeichen, wo eines hingehört. */
export function join(a: string, b: string): string {
  if (!a || !b.trim()) return a || b.trimStart();
  return /\s$/.test(a) || /^[\s.,;:!?)…]/.test(b) ? a + b : `${a} ${b}`;
}

/** Eine Abschrift ans Ende dessen, was schon dasteht – als eigener Absatz. */
export function under(base: string, said: string): string {
  return said.trim() ? (base.trim() ? `${base.trimEnd()}\n\n${said.trim()}` : said.trim()) : base;
}

/** Die ganze Abschrift statt der halben: `left` stand da (über `base`), was jemand seither dahinter schrieb, bleibt. */
export function instead(text: string, base: string, left: string, said: string): string {
  return text.startsWith(left) ? join(under(base, said), text.slice(left.length)) : under(text, said);
}

/** So viel Ton darf live fehlen (Anlauf des Mikrofons), bevor die Sicherheitskopie zählt. */
const GAP_S = 0.5;
/** Fehlt live etwas? `spoken` Sekunden liefen, `sent` gingen hinaus – die Leitung selbst weiss nur, was sie bekam. */
export const gap = (spoken: number, sent: number) => spoken - sent > GAP_S;

/** Was vom WebSocket gebraucht wird. */
export type Line = Pick<WebSocket, 'send' | 'close' | 'onmessage' | 'onclose'>;

export interface Said { text: string; complete: boolean; why: string }

export class LiveText {
  /** Fest, und was gerade noch im Werden ist. */
  text = '';
  now = '';
  /** Leer, solange die Leitung hält – sonst, warum nicht. */
  why = '';
  /** So viele Sekunden Ton gingen hinein (16 kHz, 16 Bit). */
  sent = 0;
  private line: Line | null = null;
  private waiting: ArrayBuffer[] | null = [];
  private ended = false;
  private settle: ((s: Said) => void) | null = null;
  private result: Said | null = null;

  constructor(open: () => Promise<Line>, private onChange: () => void = () => undefined, private endMs = END_MS) {
    open().then((line) => {
      if (this.result) { line.close(); return; }
      this.line = line;
      line.onmessage = (e) => this.read(String(e.data));
      line.onclose = () => this.lost('Die Leitung ist abgerissen.');
    }, (e: unknown) => this.lost(e instanceof Error && e.message ? e.message : 'Keine Verbindung.'));
  }

  /** Ein Stück Ton. */
  push(pcm: ArrayBuffer): void {
    if (this.result || this.ended) return;
    this.sent += pcm.byteLength / 32_000;
    if (this.waiting) this.waiting.push(pcm); else this.line?.send(pcm);
  }

  /** ■ – die letzten Wörter abwarten. */
  end(): Promise<Said> {
    return new Promise((resolve) => {
      if (this.result) { resolve(this.result); return; }
      this.settle = resolve;
      this.ended = true;
      if (!this.waiting) this.line?.send('{"end":true}');
      setTimeout(() => this.lost('Die letzten Wörter kamen nicht.'), this.endMs);
    });
  }

  /** ✕ – niemand braucht den Text mehr. */
  drop(): void { this.finish({ text: '', complete: true, why: '' }); }

  private read(raw: string): void {
    const m = JSON.parse(raw) as { ready?: boolean; now?: string; text?: string; done?: boolean; complete?: boolean; problem?: string };
    if (m.ready) {
      const early = this.waiting ?? [];
      this.waiting = null;
      early.forEach((p) => this.line?.send(p));
      if (this.ended) this.line?.send('{"end":true}');
    }
    if (m.now !== undefined) this.now = m.now;
    if (m.text) { this.text = join(this.text, m.text); this.now = ''; }
    if (m.problem) { this.lost(m.problem); return; }
    // «Fertig», bevor jemand anhielt: der Server hörte zu früh auf – die Aufnahme läuft noch.
    if (m.done) { this.finish({ text: this.text, complete: !!m.complete && this.ended,
      why: this.ended ? '' : 'Das Mitschreiben hat aufgehört.' }); return; }
    this.onChange();
  }

  private lost(why: string): void { this.finish({ text: this.text, complete: false, why }); }

  private finish(result: Said): void {
    if (this.result) return;
    this.result = result;
    this.why = result.why;
    this.now = '';
    this.waiting = null;
    this.line?.close();
    this.settle?.(result);
    this.onChange();
  }
}
