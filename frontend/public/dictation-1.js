// ►►► **Der Ton fürs Diktat** – vom Mikrofon (44,1 oder 48 kHz) auf 16 kHz, 16 Bit, mono: so will ihn Google. ◄◄◄
// Läuft im Ton-Faden des Browsers (AudioWorklet), je 100 ms ein Stück. Die Nummer im Namen gehört dazu: `.js` liegt ein
// Jahr im Zwischenspeicher (`firebase.json`) – wer hier etwas ändert, zählt sie hoch (`lib/use-dictation.WORKLET`).
const RATE = 16000;
const PIECE = 1600;
const HALF = 24;

class Dictation extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / RATE;
    // Tiefpass (Sinc mit Hann-Fenster): was über 8 kHz liegt, klänge nach dem Umrechnen als Zischen mit.
    const cut = Math.min(1, 1 / this.step) * 0.9;
    this.weight = (x) => {
      const a = Math.PI * x * cut;
      return cut * (a === 0 ? 1 : Math.sin(a) / a) * (0.5 + 0.5 * Math.cos((Math.PI * x) / HALF));
    };
    this.kept = new Float32Array(HALF);
    this.at = HALF;
    this.out = new Int16Array(PIECE);
    this.n = 0;
    this.port.onmessage = () => { this.flush(); this.port.postMessage(null); };
  }

  flush() {
    if (!this.n) return;
    const piece = this.out.slice(0, this.n).buffer;
    this.port.postMessage(piece, [piece]);
    this.n = 0;
  }

  process([input]) {
    if (!input || !input.length) return true;
    const x = new Float32Array(this.kept.length + input[0].length);
    x.set(this.kept);
    for (let i = 0; i < input[0].length; i++) {
      let sum = 0;
      for (const channel of input) sum += channel[i];
      x[this.kept.length + i] = sum / input.length;
    }
    for (; this.at + HALF < x.length; this.at += this.step) {
      const mid = Math.floor(this.at);
      let v = 0;
      for (let k = mid - HALF + 1; k <= mid + HALF; k++) if (k >= 0) v += x[k] * this.weight(k - this.at);
      this.out[this.n++] = Math.max(-1, Math.min(1, v)) * 32767;
      if (this.n === PIECE) this.flush();
    }
    const from = Math.max(0, Math.floor(this.at) - HALF);
    this.kept = x.slice(from);
    this.at -= from;
    return true;
  }
}
registerProcessor('dictation', Dictation);
